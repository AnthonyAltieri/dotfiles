{ config, lib, pkgs, ... }:
let
  gh = "${pkgs.gh}/bin/gh";
  extensionDir = "${config.xdg.dataHome}/gh/extensions/gh-stack";
in
{
  # GitHub's stacked-PR extension: `gh stack link <PRs bottom to top>` turns
  # chained PRs into a native GitHub stack. It isn't in nixpkgs, so activation
  # installs it once; `gh extension upgrade stack` keeps it current after that.
  home.activation.installGhStackExtension = lib.hm.dag.entryAfter [ "writeBoundary" ] ''
    if [ ! -d "${extensionDir}" ]; then
      if ! $DRY_RUN_CMD env XDG_DATA_HOME="${config.xdg.dataHome}" ${gh} extension install github/gh-stack; then
        echo "Couldn't install the gh stack extension; run: gh extension install github/gh-stack" >&2
      fi
    fi
  '';
}
