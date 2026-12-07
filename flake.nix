{
  description = "yore — a local desktop stack: senses, records, speaks, hands";

  inputs.nixpkgs.url = "github:nixos/nixpkgs/nixos-unstable";

  outputs = { self, nixpkgs }:
    let
      system = "x86_64-linux";
      pkgs = import nixpkgs { inherit system; };
      py = pkgs.python3.withPackages (ps: [ ps.textual ]);
    in
    {
      devShells.${system}.default = pkgs.mkShell {
        packages = [
          py
          pkgs.python3Packages.pytest
          pkgs.ruff
          pkgs.jq
          pkgs.playerctl
        ];
        shellHook = ''
          echo "yore dev shell — python with textual, pytest, ruff"
          echo "  make test   make run"
        '';
      };

      # `nix run` launches the TUI.
      apps.${system}.default = {
        type = "app";
        program = "${self.packages.${system}.default}/bin/yore-tui";
      };

      packages.${system}.default = pkgs.writeShellApplication {
        name = "yore-tui";
        runtimeInputs = [ py ];
        text = ''
          exec ${py}/bin/python3 ${./yore-tui.py} "$@"
        '';
      };
    };
}
