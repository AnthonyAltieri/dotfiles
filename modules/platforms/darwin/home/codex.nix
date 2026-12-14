{ config, lib, pkgs, ... }:
let
  curl = "${pkgs.curl}/bin/curl";
  mktemp = "${pkgs.coreutils}/bin/mktemp";
  rm = "${pkgs.coreutils}/bin/rm";
  binDir = "${config.home.homeDirectory}/.local/bin";
in {
  # OpenAI's standalone installer puts codex in ~/.local/bin and records it for
  # self-update, so after the first install `codex update` keeps it current.
  # The Homebrew cask lagged behind releases, so it is no longer used.
  home.activation.installCodexFromOfficialSource = lib.hm.dag.entryAfter [ "writeBoundary" ] ''
    if [ ! -x "${binDir}/codex" ]; then
      tmp_dir="$(${mktemp} -d)"

      if ! ${curl} -fsSL https://chatgpt.com/codex/install.sh -o "$tmp_dir/install.sh"; then
        ${rm} -rf "$tmp_dir"
        echo "Failed to download the Codex installer" >&2
        exit 1
      fi

      # Non-interactive skips the installer's "start now" and "remove Homebrew
      # copy" prompts. ~/.local/bin must be on PATH, or the installer appends a
      # PATH block to a shell profile.
      if ! $DRY_RUN_CMD env \
        PATH="${binDir}:/usr/bin:/bin:/usr/sbin:/sbin" \
        CODEX_HOME="${config.home.homeDirectory}/.codex" \
        CODEX_NON_INTERACTIVE=1 \
        /bin/sh "$tmp_dir/install.sh"; then
        ${rm} -rf "$tmp_dir"
        echo "Failed to install Codex" >&2
        exit 1
      fi

      ${rm} -rf "$tmp_dir"
    fi
  '';
}
