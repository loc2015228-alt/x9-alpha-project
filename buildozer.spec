[app]
title = Jarvis OS
package.name = jarvis
package.domain = org.jarvis

source.dir = .
source.include_exts = py,png,jpg,kv,atlas,mp3,json

version = 0.1

requirements = python3,kivy,pyjnius,android,requests

orientation = portrait
fullscreen = 0

android.api = 33
android.ndk = 25b
android.ndk_api = 21
android.build_tools_version = 30.0.3
android.accept_sdk_license = True

android.permissions = INTERNET,RECORD_AUDIO,CAMERA,FLASHLIGHT
