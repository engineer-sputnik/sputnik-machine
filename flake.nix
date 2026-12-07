{
  description = "Sputnik Machine — reproducible FPGA research environment";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-26.05";

  outputs = { self, nixpkgs }:
    let
      systems = [ "x86_64-linux" "aarch64-linux" ];
      forEachSystem = fn: nixpkgs.lib.genAttrs systems
        (system: fn (import nixpkgs { inherit system; }));
    in
    {
      devShells = forEachSystem (pkgs: {
        default = pkgs.mkShell {
          packages = with pkgs; [
            # apycula supplies gowin_pack/gowin_unpack; keep the same interpreter
            # for the oracle so no separate Python env is needed.
            (python3.withPackages (ps: [ ps.apycula ]))
            git
            gnumake
            yosys
            nextpnr
            openfpgaloader
            poppler-utils # pdftotext: read operator-supplied board schematic
            iverilog
            verilator
            usbutils
            gh # GitHub CLI: publishing releases (token from the operator's git credential store)
          ];

          # Do not let an unrelated user's Python site-packages affect the oracle.
          shellHook = ''
            export PYTHONNOUSERSITE=1
          '';
        };
      });
    };
}
