{ config, lib, pkgs, ... }:
let
  baseSettingsFile = ../../../home/.claude/settings.json;
  extraPlugins = config.dotfiles.claudeEnabledPlugins;
  autoMode = config.dotfiles.claudeAutoMode;
  extraEnv = config.dotfiles.claudeEnv;
  promptHooks = config.dotfiles.claudePromptHooks;
  baseSettings = builtins.fromJSON (builtins.readFile baseSettingsFile);

  # Roles add plugins, auto mode rules, environment and prompt hooks on top of the tracked settings
  # payload. When none are declared, the raw file is deployed untouched so
  # other roles stay byte-identical to home/.claude/settings.json.
  mergedSettings =
    lib.recursiveUpdate baseSettings (
      { enabledPlugins = extraPlugins; }
      // lib.optionalAttrs (autoMode != { }) {
        # "$defaults" keeps Claude Code's built-in entries in each section.
        autoMode = lib.mapAttrs (_section: entries: [ "$defaults" ] ++ entries) autoMode;
      }
      // lib.optionalAttrs (extraEnv != { }) { env = extraEnv; }
      // lib.optionalAttrs (promptHooks != [ ]) {
        # recursiveUpdate replaces lists, so keep the base hooks explicitly.
        hooks.UserPromptSubmit = (baseSettings.hooks.UserPromptSubmit or [ ]) ++ [
          {
            hooks = map (command: {
              type = "command";
              inherit command;
              timeout = 5;
            }) promptHooks;
          }
        ];
      }
    );

  settingsSource =
    if extraPlugins == { } && autoMode == { } && extraEnv == { } && promptHooks == [ ] then
      baseSettingsFile
    else
      (pkgs.formats.json { }).generate "claude-settings.json" mergedSettings;
in
{
  options.dotfiles.claudeEnabledPlugins = lib.mkOption {
    type = lib.types.attrsOf lib.types.bool;
    default = { };
    example = { "slack@claude-plugins-official" = true; };
    description = ''
      Claude Code plugins enabled in addition to those in
      `home/.claude/settings.json`, keyed `<plugin>@<marketplace>`. Merged
      into `enabledPlugins` of the managed `~/.claude/settings.json`.
      Marketplaces other than the built-in `claude-plugins-official` must
      already be declared in `extraKnownMarketplaces`.
    '';
  };

  options.dotfiles.claudeAutoMode = lib.mkOption {
    type = lib.types.attrsOf (lib.types.listOf lib.types.str);
    default = { };
    example = { environment = [ "Trusted repos: github.com/me/*" ]; };
    description = ''
      Auto mode classifier entries by section (`environment`, `allow`,
      `soft_deny`), each written as plain-English rules into `autoMode` of
      the managed `~/.claude/settings.json`. Every section keeps the built-in
      entries through a leading `"$defaults"`. Claude Code reads `autoMode`
      only from user, managed, or `--settings` settings, never from a
      project's `.claude/settings.json`.
    '';
  };

  options.dotfiles.claudeEnv = lib.mkOption {
    type = lib.types.attrsOf lib.types.str;
    default = { };
    example = { CLAUDE_CODE_SHELL = "/usr/bin/bash"; };
    description = "Environment variables written into `env` of the managed `~/.claude/settings.json`.";
  };

  options.dotfiles.claudePromptHooks = lib.mkOption {
    type = lib.types.listOf lib.types.str;
    default = [ ];
    example = [ "python3 ~/.claude/hooks/message_rules.py" ];
    description = "Commands run on every prompt, after the `UserPromptSubmit` hooks in `home/.claude/settings.json`.";
  };

  options.dotfiles.claudeSettingsSource = lib.mkOption {
    type = lib.types.path;
    readOnly = true;
    description = "Resolved source for the managed ~/.claude/settings.json.";
  };

  config = {
    dotfiles.claudeSettingsSource = settingsSource;

    home.sessionVariables = {
      CLAUDE_CONFIG_DIR = "$HOME/.claude";
    };
  };
}
