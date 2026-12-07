# Standalone unkernel LmP target

Experimental ARM64 virtual userspace target: `MACHINE=unkernel-lmp`,
`DISTRO=lmp-base`, image `dd-unkernel-lmp-image`. This is not a hardware BSP,
factory identity, OTA target or replacement for physical-machine tests.

The selected integration baseline is Scarthgap: meta-lmp
`d176612d7fc811bb8f511fcaa06dc617513c0eb5`, OE-core
`7a59dc5ee6edd9596e87c2fbcd1f2594c06b3d1b`, BitBake
`139f61fe9eec221745184a14b3618d2dfa650b91`. The generic Wrynose systemd proof
is separate. Do not claim this new target works until its own build and boot
checks pass. No layer compatibility string has been broadened.

## Integration

The cortex-a57 tune matches unkernel's emulated ARM64 instruction subset.
`linux-dummy` is deliberate: the pinned unkernel runtime supplies its own
WebAssembly kernel, kwbox and `/usr/lib/kw`. Build only the ext4 rootfs, labelled
`kwroot`, and start runtime setup and SDK transport with native systemd units.
There is no SysV post-install script or added inittab. The machine selects its
image-marker class; existing physical targets do not select these changes.
The machine removes the `wic`, `wic.gz` and `wic.bmap` formats that `lmp-base`
adds later: unkernel consumes ext4 directly, without a partitioned disk or WKS
layout. This does not change the LmP userspace or physical-target image formats.

The dedicated minimal test image uses the actual `lmp-base` distro and requires
PAM/systemd. It does not derive from `lmp-base-console-image`, which
unconditionally adds Docker and OTA utilities. Nothing here proves those
components or changes the existing factory/product images. Distro security
flags and features remain intact. The guest uses `${LMP_USER}` (normally `fio`)
and the distro's existing static UID/GID 1000 tables; no synthetic SDK user or
extra ID tables are added. Password login stays locked for this private proof,
and no passwordless sudo is installed. SDK callers explicitly select `fio` or
root; this does not assert full product login/provisioning equivalence.

## Runtime and acceptance

Pinned SDK: `0.3.0-261202-b033dc7`; archive SHA256
`8d080d9446794c444e5a86704781d23e7ce33638c795d2293338a728977a91c3`.
The external SDK is not fetched into a guest recipe or baked into this rootfs.
No guest networking, host mounts/devices or persistent guest identity.

Required acceptance: exact image hash, `/etc/os-release` identifies lmp-base,
systemd is actual PID1, boot reaches running/multi-user with no failed units,
both unkernel services active, console/SDK execution, selected sandbox controls
and a fresh boot after Reset. Record actual kernel/controller limitations.
Do not mask failed services or relax security to pass. The one-CPU generic proof
exposed only the pids controller; CPU/memory cgroups, BPF firewalling, SMP,
snapshots, Docker and OSTree/OTA need separate evidence.

## Build configuration

From this repository on the approved builder, use:

```sh
kas build kas/unkernel-lmp-base.yml
```

All external repositories in that file use exact commits. The additional
Dynamic Devices parent and distro layers retain the existing BSP's shared
class dependencies, including the unchanged signing override. The distro-layer
pin is the parent repository's recorded gitlink, not its current working HEAD.
The additional
hardware metadata layers supply recipes matched by the BSP's existing appends;
loading them does not select a physical machine or enable its device features.
Do not hide dangling appends or weaken QA to parse this target. The build uses
its own downloads/sstate directories, one concurrent BitBake task, two parser
workers and at most two compile workers. Native Clang compiles with one worker:
concurrent LLVM table generators exceeded the 3 GiB builder limit. The complete
standard LmP toolchain and LLVM targets remain unchanged, as do the memory and
swap limits. Successful completion still needs validation. Scarthgap metadata is not assumed
to reuse Wrynose sstate. This command is a configuration interface,
not evidence that the remote build has passed.

Yocto tasks run on the approved ai-tools executor, not the developer laptop.
Pinned build configuration and exact results are being prepared in the owning
`infra/experiments/unkernel-briar` experiment; this candidate is not yet validated
or published. The existing public desktop and standalone proof are unchanged.

## Source attribution

Machine tuning, rootfs label and image-marker integration are derived from
[meta-unkernel](https://github.com/thomas-roos/meta-unkernel) commit
`adf72f26fd3c0d7ed53cdfb31eaad8fc0d66e97b`, copyright2026 meta-unkernel
contributors, under MIT. See `licenses/meta-unkernel.MIT`. The systemd units
follow the separately tested Briar proof rather than upstream's SysV integration.

Assisted-by: Briar.
