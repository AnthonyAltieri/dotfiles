{ config, lib, pkgs, role, platform, ... }:
let
  host = pkgs.stdenv.hostPlatform;
  # Blood publishes toolchains for macOS arm64 and Linux x86-64/arm64 only.
  supported = host.isLinux || (host.isDarwin && host.isAarch64);
  enable = role != "sandbox" && supported;

  bloodRoot = "${config.home.homeDirectory}/.blood";

  # Upstream's installer, pinned and reviewed. It verifies each release archive
  # against the release's SHA256SUMS.txt and writes only under ~/.blood.
  installer = pkgs.fetchurl {
    url = "https://raw.githubusercontent.com/anomalyco/blood/70b83c4dea2790d1b38b5f2d94c4314a74277636/tools/install/install.sh";
    hash = "sha256-VvLWnvvKhqkR9n2vBztCYVKminyuKXV/Wqg/ILgAihA=";
  };

  # ~/.blood/bin comes first so the installer doesn't print PATH advice that
  # home.sessionPath already covers.
  installerPath = "${bloodRoot}/bin:" + lib.makeBinPath [
    pkgs.coreutils
    pkgs.curl
    pkgs.findutils
    pkgs.gawk
    pkgs.gnutar
    pkgs.gzip
  ];

  # pkgs.clang also ships cc, c++, cpp and ld. On PATH they shadow GCC, and
  # trading's release builder refuses to run when it finds two cc wrappers.
  clangOnly = pkgs.runCommand "clang-only" { } ''
    mkdir -p $out/bin
    ln -s ${pkgs.clang}/bin/clang ${pkgs.clang}/bin/clang++ $out/bin/
  '';
in
lib.mkIf enable {
  # Blood links native code with Clang 16+. macOS uses the Xcode Command Line
  # Tools' clang, so only Linux needs it from nixpkgs.
  home.packages = lib.optionals (platform == "linux") [ clangOnly ];

  home.sessionPath = [ "${bloodRoot}/bin" ];

  # Install the latest release once. After that `blood update` upgrades it, and
  # Blood fetches whichever compiler version a project pins.
  home.activation.installBloodToolchain = lib.hm.dag.entryAfter [ "writeBoundary" ] ''
    if [ ! -x "${bloodRoot}/bin/blood" ]; then
      if ! $DRY_RUN_CMD env \
        PATH="${installerPath}:/usr/bin:/bin" \
        BLOOD_HOME="${bloodRoot}" \
        /bin/sh ${installer}; then
        echo "Failed to install the Blood toolchain" >&2
        exit 1
      fi
    fi
  '';
}
