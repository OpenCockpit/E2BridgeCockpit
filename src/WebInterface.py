# Copyright (C) 2018-2027 by xcentaurix
# License: GNU General Public License v3.0
#
# The path /e2bridgecockpit of OpenWebif: the browser extension (docs/browser-extension) sends the links here. OpenWebif asks for the login.
#
#   GET  /e2bridgecockpit/   {"plugin": "E2BridgeCockpit", "version": "..."}   the test of the extension's options page
#   POST /e2bridgecockpit/   {"url": "https://..."}   a link for Process.process

import json
from urllib.parse import urlsplit

from twisted.web import resource

from .Debug import logger
from .Process import LinkError, process
from .Version import PLUGIN, VERSION

LINK = "e2bridgecockpit"   # the path in OpenWebif
TOKEN_HEADER = "X-E2BridgeCockpit"   # a link is sent with it: a page of another site can not send it with the login of the browser
MAX_BODY = 16 * 1024
SCHEMES = ("http", "https")


def validUrl(url):
    """A link comes from any web page: only a complete http(s) address without spaces and control characters is taken."""
    if not isinstance(url, str) or not url.isprintable() or " " in url:
        return False
    try:
        parts = urlsplit(url)
        return parts.scheme in SCHEMES and bool(parts.hostname)
    except ValueError:
        return False


class LinkResource(resource.Resource):
    """OpenWebif gives the requests for /e2bridgecockpit (with whatever follows) to this resource (isLeaf)."""
    isLeaf = True

    @staticmethod
    def reply(request, data, code=200):
        request.setResponseCode(code)
        request.setHeader(b"content-type", b"application/json; charset=utf-8")
        request.setHeader(b"cache-control", b"no-store")
        return json.dumps(data).encode("utf-8")

    def render_GET(self, request):
        return self.reply(request, {"plugin": PLUGIN, "version": VERSION})

    def render_POST(self, request):
        if not request.getHeader(TOKEN_HEADER):
            return self.reply(request, {"error": "forbidden"}, 403)
        try:
            body = request.content.read(MAX_BODY + 1)
            url = json.loads(body)["url"] if len(body) <= MAX_BODY else None
        except (ValueError, KeyError, TypeError):
            url = None
        if not validUrl(url):
            return self.reply(request, {"error": "url"}, 400)
        try:
            process(url)
        except LinkError as e:
            return self.reply(request, {"error": str(e)}, 409)
        except Exception:  # pylint: disable=broad-except
            logger.exception("url: %s", url)
            return self.reply(request, {"error": "process"}, 500)
        return self.reply(request, {"received": url})


def register():
    """Adds the path to OpenWebif. OpenWebif reads the pages of other plugins when it starts, so this has to be done while the plugins are loaded. The
    module that OpenWebif registers them with exists once OpenWebif has run on the box."""
    try:
        from Plugins.Extensions.WebInterface.WebChilds.Toplevel import addExternalChild  # pylint: disable=import-outside-toplevel
    except ImportError:
        logger.info("OpenWebif is not there: no links can be received")
        return
    if addExternalChild((LINK, LinkResource(), PLUGIN, VERSION)):
        logger.info("added to OpenWebif: /%s", LINK)
