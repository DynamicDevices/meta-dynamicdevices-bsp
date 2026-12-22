# Recipe parsing has the configured target MACHINE, unlike layer collection.
# Use it rather than MACHINEOVERRIDES, which native.bbclass deliberately clears.
python __anonymous () {
    if d.getVar('MACHINE') not in ('esp32s31', 'esp32s31-dd'):
        raise bb.parse.SkipRecipe('Host-tool backport is only for ESP32-S31')
}
