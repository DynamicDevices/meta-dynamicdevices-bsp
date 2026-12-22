# Espressif's esptool uses rich-click on the build host. Scarthgap already
# provides Rich 13.7, but unlike Wrynose does not extend it to native builds.
# Leave the existing target recipe and all non-S31 tuples unchanged.
BBCLASSEXTEND:append:esp32s31 = " native"
