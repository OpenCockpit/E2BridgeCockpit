# Copyright (C) 2018-2027 by xcentaurix
# License: GNU General Public License v3.0


from Plugins.Plugin import PluginDescriptor
from .Debug import logger
from .Version import VERSION


def autoStart(reason, **kwargs):
    if reason == 0 and "session" in kwargs:  # startup
        logger.info("+++ Version: %s starts...", VERSION)
        from .DownloadJob import removeLeftovers  # pylint: disable=import-outside-toplevel
        removeLeftovers()
    elif reason == 1:  # shutdown
        logger.info("--- shutdown")


def Plugins(**__kwargs):
    try:  # OpenWebif reads the pages of the plugins when it starts, which is after the plugins are loaded
        from .WebInterface import register  # pylint: disable=import-outside-toplevel
        register()
    except Exception:  # pylint: disable=broad-except
        logger.exception("not added to OpenWebif")
    return [
        PluginDescriptor(
            where=[
                PluginDescriptor.WHERE_AUTOSTART,
                PluginDescriptor.WHERE_SESSIONSTART
            ],
            fnc=autoStart,
            needsRestart=True
        )
    ]
