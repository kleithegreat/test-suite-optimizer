{
  description = "rtso - Regression Test Suite Optimizer (CS 5820 course project)";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";

  outputs =
    { self, nixpkgs }:
    let
      systems = [
        "x86_64-linux"
        "aarch64-linux"
        "x86_64-darwin"
        "aarch64-darwin"
      ];
      forAllSystems = f: nixpkgs.lib.genAttrs systems (system: f nixpkgs.legacyPackages.${system});

      # Runtime dependencies of the tool itself.
      runtimeDeps =
        ps: with ps; [
          numpy
          scipy
          coverage
        ];
      # Extra dependencies for tests, benchmarks and plots.
      devDeps =
        ps: with ps; [
          pytest
          hypothesis
          matplotlib
        ];
    in
    {
      packages = forAllSystems (
        pkgs:
        let
          py = pkgs.python3;
        in
        {
          default = py.pkgs.buildPythonApplication {
            pname = "rtso";
            version = "0.1.0";
            pyproject = true;
            src = ./.;
            build-system = [ py.pkgs.setuptools ];
            dependencies = runtimeDeps py.pkgs;
            nativeCheckInputs = [
              py.pkgs.pytestCheckHook
              pkgs.git
            ]
            ++ devDeps py.pkgs;
            # The mutation / end-to-end tests spawn subprocesses; keep the
            # sandboxed build to the fast unit and property tests.
            disabledTestPaths = [ "tests/test_end_to_end.py" ];
            pythonImportsCheck = [ "rtso" ];
            meta.mainProgram = "rtso";
          };
        }
      );

      apps = forAllSystems (pkgs: {
        default = {
          type = "app";
          program = "${self.packages.${pkgs.stdenv.hostPlatform.system}.default}/bin/rtso";
        };
      });

      devShells = forAllSystems (pkgs: {
        default = pkgs.mkShell {
          packages = [
            (pkgs.python3.withPackages (ps: runtimeDeps ps ++ devDeps ps))
            pkgs.ruff
            pkgs.git
            # `rtso` command that runs the in-tree sources (src/ is put on PYTHONPATH below)
            (pkgs.writeShellScriptBin "rtso" ''exec python -m rtso "$@"'')
          ];
          shellHook = ''
            export PYTHONPATH="$PWD/src''${PYTHONPATH:+:$PYTHONPATH}"
            export MPLBACKEND=Agg
          '';
        };
      });

      checks = forAllSystems (pkgs: {
        default = self.packages.${pkgs.stdenv.hostPlatform.system}.default;
      });

      formatter = forAllSystems (pkgs: pkgs.nixfmt-rfc-style);
    };
}
