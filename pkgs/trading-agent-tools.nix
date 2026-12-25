{ pkgs, unstable }:
let
  # Match trading's candidate-gate.yml and wasm_build_tools.nix. The exact pkg-config
  # and zstd.dev paths are part of the native build inputs, not just their versions.
  gatePin = "https://releases.nixos.org/nixpkgs/nixpkgs-26.11pre1082837.c9fe7d12cd78/nixexprs.tar.zst?narHash=sha256-6j4yqqBUvIbBn29k0y/2jqlv/YJd8CRkTBYhfm5Z/8c%3D";
  gate = (builtins.getFlake gatePin).legacyPackages.x86_64-linux;

  wasmVersion = "0.2.129";
  wasmAsset = "wasm-bindgen-${wasmVersion}-x86_64-unknown-linux-musl";
  wasmArchive = gate.fetchurl {
    url = "https://github.com/wasm-bindgen/wasm-bindgen/releases/download/${wasmVersion}/${wasmAsset}.tar.gz";
    sha256 = "82d12bb940e2d4e72e0d5605387fc1b8ca179044e012b620f0ce4e7440e8320e";
  };
  wasmBindgen = gate.runCommand "wasm-bindgen-cli-${wasmVersion}" { } ''
    tar -xzf ${wasmArchive} --strip-components=1 ${wasmAsset}/wasm-bindgen
    install -Dm755 wasm-bindgen "$out/bin/wasm-bindgen"
  '';
  wasmTools = gate.buildEnv {
    name = "trading-wasm-tools-${wasmVersion}";
    paths = [ gate.lld wasmBindgen ];
    pathsToLink = [ "/bin" ];
  };
in
assert unstable.rustc.version == gate.rustc.version;
pkgs.buildEnv {
  name = "trading-agent-tools";
  paths =
    (with pkgs; [ dbmate gh git jq nodejs pnpm ripgrep sccache uv ])
    ++ (with unstable; [ cargo clippy python313 rustc rustfmt ])
    ++ [ gate.gcc gate.pkg-config wasmTools ];
  pathsToLink = [ "/bin" ];

  # These links retain the pinned inputs and let an unprivileged checkout
  # satisfy trading's existing cache checks without running Nix.
  postBuild = ''
    mkdir -p "$out/share/trading-agent-tools"
    ln -s ${wasmTools} "$out/share/trading-agent-tools/wasm-tools"
    ln -s ${gate.pkg-config} "$out/share/trading-agent-tools/pkg-config"
    ln -s ${gate.zstd.dev} "$out/share/trading-agent-tools/zstd-dev"
  '';
}
