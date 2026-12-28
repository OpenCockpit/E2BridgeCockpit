# Copyright (C) 2018-2027 by xcentaurix
# License: GNU General Public License v3.0
#
# The download of the video of a link, after LinkCheck: a job of JobCockpit that runs yt-dlp. yt-dlp also downloads a link that is a video file itself.
# It writes to a hidden folder in the movie directory; the finished video is moved out of it under the name of a recording.

import glob
import os
import shutil
import tempfile
import time
from urllib.parse import urlsplit

from twisted.internet import reactor

from Components.config import config
from Components.Task import AbortedPostcondition, Condition, Job, Task
from Plugins.SystemPlugins.JobCockpit.JobSupervisor import JobSupervisor
try:
    from Plugins.SystemPlugins.CacheCockpit.FileManager import FileManager
except Exception:  # pylint: disable=broad-except  # MovieCockpit's cache is optional
    FileManager = None

from .Debug import logger
from .FileUtils import writeFile
from .JobUtils import getPendingJobs
from .LinkCheck import YT_DLP, errorMessage, getAttempts
from .ParserMetaFile import ParserMetaFile
from .RecordingUtils import calcRecordingFilename
from .Version import ID
from .__init__ import _

WORK_DIR = ".e2bridgecockpit-"   # and random characters: the folder of a download in the movie directory
PROGRESS = "BRC-PROGRESS "   # the lines of the output of yt-dlp that are read here
MAX_TITLE = 150              # bytes: a file name has 255 at most, with the date, the channel and the extensions
MAX_CHANNEL = 50

DOWNLOAD = [
    "--progress", "--newline", "--match-filters", "!is_live", "--merge-output-format", "mp4/mkv",
    "--progress-template", "download:" + PROGRESS + "%(progress._percent_str)s",
]


def movieDirectory():
    """The movie directory of Enigma2, None if there is none that can be written to."""
    path = config.usage.default_path.value
    return path if path and os.path.isdir(path) and os.access(path, os.W_OK) else None


def shorten(text, size):
    """The text in one line, of size bytes at most."""
    return " ".join(str(text).split()).encode("utf-8")[:size].decode("utf-8", "ignore").strip()


def getTitle(url, info):
    return shorten(info.get("fulltitle") or urlsplit(url).hostname, MAX_TITLE)


def removeLeftovers():
    """Removes the folders of the downloads that a restart of enigma2 has ended."""
    movie_dir = movieDirectory()
    if movie_dir:
        for path in glob.glob(os.path.join(glob.escape(movie_dir), WORK_DIR + "*")):
            logger.info("path: %s", path)
            reactor.callInThread(shutil.rmtree, path, True)


def isPending(url):
    return any(job.url == url for job in getPendingJobs(ID))


def addDownload(url, movie_dir, info):
    """info: see LinkCheck"""
    manager = JobSupervisor.getInstance().getJobManager(ID)

    def failed(job, task, problems):
        # no message for a download that the user has aborted
        return False if isinstance(problems[0], AbortedPostcondition) else manager.notifyFailed(job, task, problems)

    manager.AddJob(DownloadJob(url, movie_dir, info), onFail=failed)


class DownloadJob(Job):

    def __init__(self, url, movie_dir, info):
        Job.__init__(self, "Download: " + getTitle(url, info))
        self.url = url
        self.target_path = ""   # the recording, when it is there (the jobs of all plugins have it, see JobUtils)
        DownloadTask(self, url, movie_dir, info)


class RecordingPostcondition(Condition):
    """There is a recording. The return code of yt-dlp is not enough: it is 0, too, if a live stream has been skipped."""

    def check(self, task):
        return bool(task.job.target_path)

    def getErrorMessage(self, task):
        return errorMessage(task.messages)


class DownloadTask(Task):

    def __init__(self, job, url, movie_dir, info):
        Task.__init__(self, job, "yt-dlp")
        self.setTool("python3")
        self.postconditions = [RecordingPostcondition()]
        self.url = url
        self.movie_dir = movie_dir
        self.work_dir = ""
        self.info = info
        self.attempts = getAttempts(url)
        self.messages = []
        self.buffers = {"out": b"", "err": b""}

    def prepare(self):
        self.work_dir = tempfile.mkdtemp(prefix=WORK_DIR, dir=self.movie_dir)
        self.nextAttempt()

    def nextAttempt(self):
        self.messages = []
        self.args = YT_DLP + DOWNLOAD + self.attempts.pop(0) + ["--paths", self.work_dir, "--output", "video.%(ext)s", "--", self.url]

    def processFinished(self, returncode):
        logger.info("returncode: %s, messages: %s", returncode, self.messages)
        if returncode and self.attempts:
            self.nextAttempt()
            self.container.execute(self.cmd, *self.args)
        else:
            Task.processFinished(self, returncode)

    # The output comes in pieces that end anywhere, also in the middle of a character

    def processStdout(self, data):
        self.processData("out", data)

    def processStderr(self, data):
        self.processData("err", data)

    def processData(self, name, data):
        *lines, self.buffers[name] = (self.buffers[name] + data).split(b"\n")
        for line in lines:
            self.processLine(line.decode("utf-8", "replace").strip())

    def processLine(self, line):
        if line.startswith(PROGRESS):
            try:
                # video and audio are downloaded one after the other, the video first: the short second round does not set the progress back
                self.progress = max(self.progress, int(float(line[len(PROGRESS):].strip(" %"))))
            except ValueError:   # the size is not known
                pass
        elif line:
            self.messages.append(line)

    def afterRun(self):
        """Before the postcondition is checked. Not for an aborted task: it has no return code."""
        if self.returncode == 0:
            for name in os.listdir(self.work_dir):
                base, ext = os.path.splitext(name)
                if ext == ".unknown_video":   # yt-dlp's extension for a file that is something else (a zip file)
                    self.messages.append(_("The link is not a video"))
                elif base == "video":   # video.f137.mp4: a part that has not been merged
                    try:
                        self.saveRecording(os.path.join(self.work_dir, name))
                    except OSError as e:
                        logger.error("name: %s, exception: %s", name, e)
                        self.messages.append(str(e))

    def saveRecording(self, video):
        now = int(time.time())
        info = self.info
        title = getTitle(self.url, info)
        channel = info.get("channel") or info.get("uploader") or urlsplit(self.url).hostname
        channel = shorten(channel, MAX_CHANNEL).replace(" - ", " ")   # " - " separates the parts of the file name
        base = calcRecordingFilename(now, channel, title, self.movie_dir)
        path = base + os.path.splitext(video)[1]
        os.replace(video, path)
        self.job.target_path = path
        logger.info("path: %s", path)
        if info.get("description"):
            writeFile(base + ".txt", info["description"])
        ParserMetaFile(path).updateMeta({"name": title, "rec_time": now, "length": int(info.get("duration") or 0)})
        if FileManager:
            try:
                FileManager.getInstance("MVC").loadDatabaseFile(path)
            except Exception:  # pylint: disable=broad-except  # the recording is there, MovieCockpit finds it when it reads the directory again
                logger.exception("path: %s", path)

    def cleanup(self, failed):
        # JobCockpit's job manager lists a failed job anyway, and a second time if it has "keep"
        self.job.keep = not failed
        if self.work_dir:
            reactor.callInThread(shutil.rmtree, self.work_dir, True)
