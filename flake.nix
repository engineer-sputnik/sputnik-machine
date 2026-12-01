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
            python3
            git
            gnumake
            yosys
            iverilog
            verilator
            usbutils
          ];

          # Do not let an unrelated user's Python site-packages affect the oracle.
          shellHook = ''
            export PYTHONNOUSERSITE=1
          '';
        };
      });
    };
}
