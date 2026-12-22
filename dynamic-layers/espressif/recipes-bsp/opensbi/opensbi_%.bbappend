# The vendor SRCREV 6597eea853574f697ebfa4a77db552a6977459bf declares
# OPENSBI_VERSION_MAJOR=1 and OPENSBI_VERSION_MINOR=6, not Scarthgap's 1.4.
# This override applies only to the vendor S31 machine family.
PV:esp32s31 = "1.6"

# The vendor replaces do_install, including its own cleanup. Scarthgap then
# appends the same cleanup again. Finalise only this exact S31 combination into
# one install plus one cleanup; reject changed tasks rather than dropping hooks.
python __anonymous () {
    if d.getVar('MACHINE') in ('esp32s31', 'esp32s31-dd'):
        cleanup = [
            'rm -r ${D}/include',
            'rm -r ${D}/lib*',
            'rm -r ${D}/share/opensbi/*/${RISCV_SBI_PLAT}/firmware/payloads',
        ]
        expected = ['oe_runmake DESTDIR=${D} install'] + \
            cleanup[:2] + [cleanup[2] + ' || true'] + cleanup
        body = d.getVar('do_install', False)
        commands = [line.strip() for line in body.splitlines()
                    if line.strip() and not line.lstrip().startswith('#')]
        if commands != expected:
            bb.fatal('OpenSBI S31 install task changed; review the Scarthgap cleanup correction')
        # setVar outside parsing replaces the composed value and its overrides/
        # appends, retaining task flags. Do not append another cleanup block.
        d.setVar('do_install', '''
    oe_runmake DESTDIR=${D} install
    rm -rf "${D}/include"
    rm -rf "${D}"/lib*
    rm -rf "${D}"/share/opensbi/*/${RISCV_SBI_PLAT}/firmware/payloads
''')
}
