# Copyright (C) 2018-2027 by xcentaurix
# License: GNU General Public License v3.0
#
# What is done with a link that was received: a live stream is played on the TV, any other video is downloaded.

import Screens.Standby
from Screens.MessageBox import MessageBox
from Tools.Notifications import AddNotification, AddPopup, RemovePopup

from .Debug import logger
from .DownloadJob import addDownload, getTitle, isPending, movieDirectory
from .LinkCheck import LinkCheck, videoLink
from .Version import PLUGIN
from .__init__ import _

POPUP_TIMEOUT = 5
MAX_SHOWN = 300   # characters of a link in a message
checks = {}       # link: LinkCheck, the ones that are running


class LinkError(Exception):
    """The link is not processed; the text is for the user of the browser."""


def process(url):
    """Called in the main thread, the browser waits for the end of it: something that takes long has to go into a job or a process."""
    logger.info("url: %s", url)
    url = videoLink(url)
    movie_dir = movieDirectory()
    if not movie_dir:
        raise LinkError(_("The movie directory of the box is not available"))
    if url in checks or isPending(url):
        raise LinkError(_("Already in the downloads"))
    checks[url] = LinkCheck(url, lambda info, error: linkChecked(url, movie_dir, info, error))


def linkChecked(url, movie_dir, info, error):
    checks.pop(url, None)
    if error:
        text = url if len(url) <= MAX_SHOWN else url[:MAX_SHOWN] + "..."
        AddNotification(MessageBox, text + "\n" + _("Error") + ": " + error, type=MessageBox.TYPE_ERROR)
    elif not info.get("stream"):
        addDownload(url, movie_dir, info)
        AddPopup(_("Download added:") + "\n" + getTitle(url, info), MessageBox.TYPE_INFO, POPUP_TIMEOUT, PLUGIN)
    elif Screens.Standby.inStandby:
        # it would start when the box is switched on, whenever that is
        AddNotification(MessageBox, _("The box was in standby, this live stream was not played:") + "\n" + getTitle(url, info), type=MessageBox.TYPE_INFO)
    else:
        from .LivePlayer import playLive  # pylint: disable=import-outside-toplevel  # the infobar is not there yet when the plugins are loaded
        RemovePopup(PLUGIN)
        playLive(info["stream"], getTitle(url, info))
