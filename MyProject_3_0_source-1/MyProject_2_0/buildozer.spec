[app]
title = MyProject DJ Studio
package.name = myproject
package.domain = com.carterdj
source.dir = .
source.include_exts = py,java,kv,png,jpg,ttf,mp3,ogg,wav
version = 3.0.0
requirements = python3,kivy,pyjnius
orientation = portrait
fullscreen = 0

android.add_src = android_src
android.permissions = INTERNET,READ_MEDIA_AUDIO,READ_EXTERNAL_STORAGE
android.api = 35
android.minapi = 23
android.archs = arm64-v8a
android.accept_sdk_license = True

[buildozer]
log_level = 2
warn_on_root = 1
