# Copyright (C) 2018-2027 by xcentaurix
# License: GNU General Public License v3.0
#
# The first thing that is done with a link: yt-dlp finds out what it is, without downloading it. This is no job of JobCockpit, as a live stream would
# have to wait for the downloads there. yt-dlp runs as a process of its own (its work would block the GUI otherwise, and a process can be killed).

import json
import re
import time
from urllib.parse import urlsplit

from enigma import eConsoleAppContainer
from twisted.internet import reactor

from .Debug import logger
from .__init__ import _

INFO = "BRC-INFO "       # the lines of the output of yt-dlp that are read here
PARTS = "BRC-PARTS "
DATE = "BRC-DATE "
TIMEOUT = 150            # seconds, for all attempts together: yt-dlp's default clients for YouTube need up to 45 s on the box
MAX_MESSAGE = 300

YOUTUBE_HOSTS = ("youtube.com", "youtu.be", "youtube-nocookie.com")
# YouTube: the client that needs no JavaScript (see TMDBCockpit, YouTubeVideoUrl: 5 s on the box instead of 45 s), then yt-dlp's default ones
YOUTUBE_CLIENTS = (["--extractor-args", "youtube:player_client=visionos"], [])

YT_DLP = [
    "python3", "-I", "-m", "yt_dlp",    # -I: python does not import from the current directory
    "--ignore-config", "--quiet", "--socket-timeout", "15", "--no-playlist", "--playlist-items", "1",
    # H.264 and AAC if there are any: the decoder of the box does not play the AV1 and VP9 streams of YouTube
    # up to 1080p: it does not play H.264 in 4K either (black picture with sound); more only if there is nothing smaller
    "--format-sort", "vcodec:h264,res:1080,acodec:aac",
]
CHECK = [
    "--simulate",
    # for a live stream: the player gets one address, so video and audio should be in one HLS stream
    "--format", "b[protocol*=m3u8][vcodec^=avc1]/bv*[protocol*=m3u8][vcodec^=avc1]+ba[protocol*=m3u8]/b/bv*+ba/b*",
    # fulltitle: yt-dlp adds the time to the title of a live stream
    "--print", INFO + "%(.{fulltitle,channel,uploader,description,duration,is_live,url,http_headers})j",
    "--print", PARTS + "%(requested_formats.0.{manifest_url,http_headers})j",
]
# A page that has no video, maybe not yet: yt-dlp prints nothing of it, unless it ignores that
NO_VIDEO = "No video formats found!"
GET_DATE = ["--simulate", "--ignore-no-formats-error", "--print", DATE + "%(.{timestamp,release_timestamp})j"]
HEADERS = ("User-Agent", "Referer", "Origin")   # the ones that a server may check

# ZDF: the page of a live channel, and that of a series or a collection with the video that was selected there
ZDF_VIDEO = re.compile(r"https?://(?:www\.)?zdf\.de/(?:live-tv/|(?!video/|play/)[^#]*#(?:.*&)?focus=)([\w-]+)")


def videoLink(url):
    """The link that yt-dlp understands. It takes these pages of ZDF for a list: an empty one, or one whose first video is not the selected one."""
    match = ZDF_VIDEO.match(url)
    return "https://www.zdf.de/play/" + match[1] if match else url


def isYouTube(url):
    host = urlsplit(url).hostname or ""
    return any(host == name or host.endswith("." + name) for name in YOUTUBE_HOSTS)


def getAttempts(url):
    """The additional options of yt-dlp for each attempt."""
    if isYouTube(url):
        return list(YOUTUBE_CLIENTS)
    # The site of the link, as a browser sends it: some servers refuse the video without it (RedTube: "410 Gone"), and not every extractor sets it
    parts = urlsplit(url)
    return [["--add-headers", "Referer:%s://%s/" % (parts.scheme, parts.netloc.rpartition("@")[2])]]


def errorMessage(messages):
    """The text for the user from the messages of yt-dlp."""
    errors = [line for line in messages if line.startswith("ERROR: ")] or messages
    if not errors:
        return _("No video was found")
    return errors[-1].removeprefix("ERROR: ").split("; please report")[0][:MAX_MESSAGE]


def streamPath(info, parts):
    """The path of the service of a live stream: its address, and the HTTP headers in the form that servicemp3 reads. Empty if it can not be played."""
    # video and audio are separate: only the playlist that has both is one address
    url, source = (info["url"], info) if info.get("url") else (parts.get("manifest_url"), parts)
    if not url or urlsplit(url).scheme not in ("http", "https"):
        return ""
    headers = source.get("http_headers") or {}
    headers = "&".join(name + "=" + headers[name] for name in HEADERS if headers.get(name) and "&" not in headers[name])
    return url.split("#")[0] + ("#" + headers if headers else "")


def announcement(date):
    """The text for a video that is not there yet, empty if it should be."""
    start = date.get("release_timestamp") or date.get("timestamp") or 0
    if start <= time.time():
        return ""
    return _("The video is not available yet, it is announced for %s") % time.strftime("%d.%m.%Y %H:%M", time.localtime(start))


class LinkCheck:
    """Calls callback(info, error) in the main thread: info is what yt-dlp knows about the video, with "stream" for a live stream (see streamPath); it
    is None if there is an error, a text for the user."""

    def __init__(self, url, callback):
        self.url = url
        self.callback = callback
        self.attempts = getAttempts(url)
        self.output = self.errors = b""
        self.error = ""   # the one of the last attempt, while the date is looked up
        self.container = eConsoleAppContainer()
        self.container.appClosed.append(self.finished)
        self.container.stdoutAvail.append(self.addOutput)
        self.container.stderrAvail.append(self.addErrors)
        self.timer = reactor.callLater(TIMEOUT, self.timeout)
        self.execute(CHECK + self.attempts.pop(0))

    def execute(self, options):
        self.output = self.errors = b""
        args = YT_DLP + options + ["--", self.url]
        self.container.execute(args[0], *args)

    def addOutput(self, data):
        self.output += data

    def addErrors(self, data):
        self.errors += data

    def read(self, prefix):
        """The data in the line of the output with this prefix."""
        for line in self.output.decode("utf-8", "replace").splitlines():
            if line.startswith(prefix):
                return json.loads(line[len(prefix):])
        return {}

    def finished(self, returncode):
        logger.info("returncode: %s, errors: %s", returncode, self.errors)
        if returncode and self.attempts:
            self.execute(CHECK + self.attempts.pop(0))
            return
        info = self.read(INFO)
        if not self.error and (returncode or not info):
            self.error = errorMessage(self.errors.decode("utf-8", "replace").splitlines())
            if NO_VIDEO in self.error:
                self.execute(GET_DATE)
                return
        self.timer.cancel()
        if self.error:
            self.callback(None, announcement(self.read(DATE)) or self.error)
            return
        if info.get("is_live"):
            info["stream"] = streamPath(info, self.read(PARTS))
            if not info["stream"]:
                self.callback(None, _("The live stream can not be played"))
                return
        self.callback(info, "")

    def timeout(self):
        logger.info("url: %s", self.url)
        self.container.kill()   # there is no appClosed after it
        self.callback(None, self.error or _("The site does not answer"))
