# E2BridgeCockpit (BRC)
Enigma2 plugin for links that are sent from a web browser: right-click a link, select *Send to E2*, and the box downloads the video, or plays it on the TV
if it is a live stream.

![Send to E2 in the context menu of a link](s1.png)

## Features
- The browser extension *Send to E2* (Chrome, Edge) adds the entry *Send to E2* to the context menu of http and https links.
- The plugin receives the link through OpenWebif (`/e2bridgecockpit`) and downloads the video with yt-dlp: from YouTube and the other sites that yt-dlp
  supports, or directly if the link is a video file.
- A live stream (of YouTube or Twitch, for example, or the address of an HLS stream) is played on the TV at once, also during a download. *Stop* leads back
  to the channel, or to the recording that was playing.
- The downloads are jobs of JobCockpit, one after the other. They can be watched and aborted there.
- The finished video is in the movie directory of Enigma2, with its title, channel, description and length for MovieCockpit.
- H.264 video up to 1080p is preferred, as not every box can play the other formats of YouTube or H.264 in 4K.
- OpenWebif's login protects it.

## Browser extension
1. Download [browser-extension.zip](https://opencockpit.github.io/E2BridgeCockpit/browser-extension.zip) and unpack it into a folder of its own. (The same files are in the folder
   `docs/browser-extension`.)
2. Open `chrome://extensions` (Edge: `edge://extensions`) and switch on *Developer mode*.
3. Select *Load unpacked* and choose that folder, the one with the file `manifest.json` in it. The browser loads the
   extension from there, so the folder has to stay.
4. Click the icon of the extension, enter the address of the box and the login of OpenWebif, and select *Save and test*. The browser asks for the permission to
   access the box.

## Attention
- Of a playlist only the first video is downloaded. Live streams are only played, not recorded.
- yt-dlp first has to find out what the link is, so it takes some seconds until the live stream starts or the download is added.
- A live stream starts when the menus on the TV are closed. It is not played if the box is in standby.
- The address of a live stream can expire (after about 6 hours for YouTube). Send the link again then.
- Sites change often: if downloads from a site fail, a newer version of yt-dlp may help (`opkg update && opkg upgrade python3-yt-dlp`).
- yt-dlp needs ffmpeg on the box to join video and audio.
- OpenWebif is required, and it must have run once on the box. Restart Enigma2 after installing E2BridgeCockpit.
- The extension stores the password unencrypted in the browser profile. With an http address it also goes over the network unencrypted.
- For an https address with a self-signed certificate, open OpenWebif in the browser once and accept the certificate.

## Disclaimer
The project author is not responsible for how this software is used by others. It is not intended to be used for accessing or distributing copyrighted materials without authorization.
Users are solely responsible for determining the legality of their actions.

This repository has no control over the streams, links, or the legality of the content provided by the different hosts (including all mirror sites). It is the end user's responsibility to ensure the legal use of these streams, and we strongly recommend verifying that the content complies with all applicable laws, including copyright laws and regulations of your country's jurisdiction before use.

## Limitations
- Tested on OpenViX and OpenATV with DM900.

## Installation
The plugin will be installed as a dependency, no explicit installation required.

## Wiki
- https://github.com/OpenCockpit/E2BridgeCockpit/wiki
