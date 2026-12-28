# Copyright (C) 2018-2027 by xcentaurix
# License: GNU General Public License v3.0
#
# Plays a live stream on the TV.

from enigma import eServiceReference
from twisted.internet import reactor

from Components.config import config
from Screens.InfoBar import MoviePlayer
from Tools.Notifications import AddNotificationWithID, RemovePopup

from .Debug import logger

NOTIFICATION = "E2BridgeCockpitLive"
RESUME_DELAY = 2   # seconds until the service that was interrupted can seek


def playLive(path, name):
    """Plays it instead of the live stream of an earlier link, or else as soon as no menu is open: a notification is shown by the infobar or a player."""
    logger.info("name: %s, path: %s", name, path)
    ref = eServiceReference(eServiceReference.idServiceMP3, 0, path)
    ref.setName(name)
    if LivePlayer.active:
        LivePlayer.active.switchTo(ref)
    else:
        RemovePopup(NOTIFICATION)   # one that is still waiting for a menu to be closed
        AddNotificationWithID(NOTIFICATION, LivePlayer, ref)


def filePosition(nav):
    """(service reference, position) of the file that is played, None if it is something else."""
    ref = nav.getCurrentlyPlayingServiceReference()
    service = nav.getCurrentService()
    seek = service and service.seek()
    if ref and ref.getPath().startswith("/") and seek:
        error, position = seek.getPlayPosition()
        if not error:
            return ref, position
    return None


def resumeFile(nav, ref, position):
    service = nav.getCurrentService()
    seek = service and service.seek()
    if seek and nav.getCurrentlyPlayingServiceReference() == ref:
        logger.info("position: %s", position)
        seek.seekTo(position)


class LivePlayer(MoviePlayer):
    """The player of enigma2 without what is for files only: resume points, the questions at the end and the list of the recordings."""

    ENABLE_RESUME_SUPPORT = False
    active = None

    def __init__(self, session, service):
        self.interrupted = filePosition(session.nav)   # MoviePlayer plays it again when it is closed, but from the start
        MoviePlayer.__init__(self, session, service)
        self.skinName = "MoviePlayer"
        LivePlayer.active = self
        self.onClose.insert(0, self.beforeClose)
        self.onClose.append(self.afterClose)

    def switchTo(self, service):
        self.cur_service = service
        self.session.nav.playService(service)

    def beforeClose(self):
        LivePlayer.active = None
        # MoviePlayer saves it as the last movie, where the movie list opens
        self.cur_service = eServiceReference(config.usage.last_movie_played.value)

    def afterClose(self):
        if self.interrupted:
            reactor.callLater(RESUME_DELAY, resumeFile, self.session.nav, *self.interrupted)

    def leavePlayer(self):
        self.handleLeave("quit")

    def leavePlayerOnExitCallback(self, answer):
        if answer:
            self.leavePlayer()

    def doEofInternal(self, playing):
        logger.info("playing: %s, self.execing: %s", playing, self.execing)
        if self.execing:
            self.leavePlayer()

    def showMovies(self):
        pass
