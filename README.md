# FPM GUI

Minimal MIT-licensed PySide6 desktop frontend for [jordansissel/fpm](https://github.com/jordansissel/fpm). FPM itself is a separate dependency. No custom theme, web server, shell execution or automatic privilege elevation.

## Run on Arch / KDE

Install Python and Qt bindings:

```sh
sudo pacman -S --needed python pyside6 ruby base-devel
```

Install FPM if absent, following its [upstream instructions](https://fpm.readthedocs.io/en/latest/installation.html). One user-local approach is:

```sh
gem install --user-install --no-document fpm
export PATH="$(ruby -r rubygems -e 'puts Gem.user_dir')/bin:$PATH"
fpm --help
```

Then, from this source directory:

```sh
python fpm_gui.py
```

Use the full path to the gem's `bin/fpm` in the executable box if it is not on the desktop session's PATH. Click **Load CLI help** after changing the executable. No FPM version is assumed. The common format list is only a fallback until help loads.

Optional local Arch installation, from this directory:

```sh
makepkg -si
```

This installs an application menu entry and `fpm-gui`. The PKGBUILD uses local source files, with SKIP checksums for local development; it is not a published AUR package. It does not install FPM. Optional Python packaging is supported with `pip install .` inside a virtual environment; the Arch package also installs the desktop entry.

## Use

1. Select source and target formats. Both selectors are editable.
2. Enter metadata, dependency lines, and the output path. Use absolute output paths to avoid ambiguity. `Input base directory` maps to FPM's `--chdir`; inputs are resolved by FPM.
3. Add files, directories, or literal package names / `source=destination` mappings. Remove selected inputs if needed.
4. In **All options**, select a discovered signature and add it. Values are literal: do not surround them with quotes. Check **Takes value** for value-bearing flags; uncheck it for switches. Rows are editable and repeatable. Both positive and negative variants are provided for boolean flags.
5. Extra arguments use POSIX quoting, parsed by Python `shlex.split`. Shell operators, substitutions and variables are not executed or expanded. This field can express options unknown to the help parser. All normal flags precede `--` and the input operands.
6. Review the command preview and click **Run**. Output streams to the log. **Cancel** sends terminate, then kills the direct FPM process after three seconds if needed. Exit code and process status are shown.

Help is loaded asynchronously from the selected executable's actual `--help`, including format-specific options. If its layout differs, use editable rows or extra arguments and consult the full **CLI help** tab. Defaults remain FPM's own unless explicitly supplied. Avoid duplicating a flag between common fields and advanced options; FPM decides how duplicates behave.

## Limits

- This is a minimal frontend, not a package validator. Formats may require additional tools (`rpmbuild`, `tar`, compressors, language tooling, etc.). FPM reports missing dependencies or unsupported combinations.
- There is no interactive terminal/stdin support. Flags such as `--edit`, tools that prompt, or password requests may fail or wait; use noninteractive options or run the preview in a terminal when needed.
- Cancellation controls the direct FPM process, not an entire descendant process tree. A child build tool may outlive FPM. FPM can leave partial output or temporary files after cancellation.
- FPM and selected packaging scripts run with your normal user permissions. FPM features can run build hooks and scripts; use trusted inputs. The GUI never invokes sudo.
- Output keeps the latest 10,000 text blocks. Settings and logs are not persisted. The process inherits the GUI's working directory and environment.
- Offscreen checks do not establish native KDE/Wayland appearance, file dialog integration, or correctness of every target format.

## Verification

```sh
QT_QPA_PLATFORM=offscreen python tests/integration.py
```

Set `FPM_TEST_EXECUTABLE=/absolute/path/to/fpm` if necessary. This requires PySide6 and FPM. The fixture records actual FPM 1.18.0 help. Tests check parsing, literal argument construction, Qt discovery, an actual dir-to-tar build and its content, streaming output, cancellation and missing-executable recovery. The fixture count comparison is intended for FPM 1.18.0; adapt it when deliberately testing a different release.

Inspected upstream `lib/fpm/command.rb` and the CLI reference on 2026-12-02; runtime-tested with the independently installed FPM 1.18.0 gem and PySide6 6.12.0. Arch `makepkg`, native KDE interaction and other package targets were not tested.
