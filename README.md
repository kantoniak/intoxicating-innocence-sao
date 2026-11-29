# Intoxicating Innocence SAO

A blinky [SAO (Simple Add-on/Shitty Add-on)](https://hackaday.io/project/52950-shitty-add-ons/log/159806-introducing-the-shitty-add-on-v169bis-standard) celebrating [Dagoth Ur](https://en.uesp.net/wiki/Lore:Dagoth_Ur), the beloved villain of [TES 3: Morrowind (2002)](https://en.uesp.net/wiki/Morrowind:Morrowind).

<img src="readme/banner.jpg" alt="Screenshot from Morrowind: Final encounter with Dagoth Ur" />

> [[Listen on YouTube](https://www.youtube.com/watch?v=fsXzoQte2kw)]: What a fool you are. I'm a god. How can you kill a god? What a grand and intoxicating innocence. How could you be so naive? There is no escape. No Recall or Intervention can work in this place. Come. Lay down your weapons. It is not too late for my mercy. — *Dagoth Ur*

The project consists of:
* PCB design (see [hardware/](./hardware/))
* Mask model:
  * Front model (see [enclosure/mask/](./enclosure/mask/))
  * Negative volume, an envelope for the PCB and mounting elements (see [enclosure/pcb-envelope/](./enclosure/pcb-envelope/))

Some components are available in the repository only as scripts that generate resources.

## Assembly

It's quick - you only need a screwdriver (Hexagonal M2 or Torx 6) and light soldering.

> [!IMPORTANT]
> Before starting, check the contents of your kit. I have spares if anything is missing or damaged.
> You should have:
> * 3D‑printed mask model
> * Custom PCB
> * 1 shrouded SAO connector
> * 3 red LEDs
> * 1 M2 screw

1. Solder the LEDs with the red emitters **on the front side (with the quote)** (the short leg is negative pole and goes through the square GND pad).
2. Solder the SAO connector **on the back side (with the SMD components)**.
3. Insert the PCB into the 3D-printed mask, LEDs first. Screw the PCB in place.

> [!TIP]
> The programming pads are on a 0.1" grid for easy access.
> You only need `3V3`, `GND`, and `SWIO`; they are in a straight line.
>
> For flashing, use PlatformIO with the open‑source
> **[minilink](https://github.com/cnlohr/ch32fun/blob/master/minichlink/README.md)** programmer.
> Elliot also wrote a [Pico‑based flasher](https://github.com/hexagon5un/pico_ch32v003_prog/) (not tested by me).

## Enclosure

The enclosure consists of a generated 3D model of the mask and a subtracted negative volume for mounting the PCB and brass heat-set inserts.

### The mask

The mask is a custom 3D model processed through a Blender pipeline that applies texture-based displacement.

> [!NOTE]
> This repository provides only custom meshes and textures. **Copyrighted textures are not included**, so the generator falls back to simpler checked-in placeholders by default.
> If you wish to generate displacement from the original textures, please:
> 1. Purchase a copy of *The Elder Scrolls III: Morrowind* (it's a great game, why don't you have it yet?! :smile:)
> 2. Unpack `Morrowind.bsa` using [Bethesda Archive Extractor](https://www.nexusmods.com/skyrimspecialedition/mods/974) or [`bsatool`](https://wiki.openmw.org/index.php/Apps#bsatool).
> 3. Copy and rename textures into `enclosure/mask/assets/`:
>    * `tx_dagoth_mask.dds` as `texture-base.dds`;
>    * `tx_dagoth_prong.dds` as `texture-prong.dds`.

Use the Python script generate the STL model. You can optionally export a Blender file for tweaking.
```bash
# Install uv if not available
sudo apt install pipx && pipx install uv

# Create and activate venv
cd enclosure/mask/
uv venv ~/.venvs/intoxicating-innocence-sao --python 3.13

# Configure environment on activation/deactivation
echo 'export UV_PROJECT_ENVIRONMENT="$VIRTUAL_ENV"' >> ~/.venvs/intoxicating-innocence-sao/bin/activate
sed -i 's/deactivate () {/deactivate () {\n    unset UV_PROJECT_ENVIRONMENT/' ~/.venvs/intoxicating-innocence-sao/bin/activate

# Activate the env and install deps
source ~/.venvs/intoxicating-innocence-sao/bin/activate
uv sync

# Check generator options
uv run mask-generator.py --help

# Generate mask STL and .blend files to enclosure/mask/exports/
uv run mask-generator.py --output-blend
```
The scripts target Blender 5.2 LTS and Python 3.13.

### Negative volume

The negative volume is built from a headless Python script that generates exports the envelope (for PCB clearance and brass heat-set inserts). Use FreeCAD 1.0 stable.

#### Windows

1. Add FreeCAD's `bin/` directory to `PATH`. Usually `C:\Program Files\FreeCAD 1.0\bin\`
2. Generate the model:

    ```powershell
    cd enclosure/pcb-envelope/
    freecadcmd model.py
    ```

#### Linux

1. Install FreeCAD:

    ```bash
    # Install FreeCAD
    sudo add-apt-repository ppa:freecad-maintainers/freecad-stable
    sudo apt update
    sudo apt install freecad
    ```
2. Generate the model:

    ```bash
    cd enclosure/pcb-envelope/
    freecadcmd model.py
    ```

## PCB

The PCB was designed in KiCad. See `hardware/` for the source files and releases for generated outputs.

<p align="center">
  <a href="readme/preview-pcb.png">
    <img src="readme/preview-pcb-thumb.jpg" alt="Previews of Intoxicating Innocence SAO PCB" />
  </a>
</p>

## License

This project is licensed under the `CERN-OHL-S-2.0` license - see the [LICENSE](LICENSE) file for details.
