# Donkey Kong Land: Dixie Edition

> *For too long, one Kong has been riding along on someone else's adventure. He wears a red cap. He
> says "hey" a lot. His signature move is the cartwheel, which, let's be honest, is just falling over
> with intent. He has never once, in recorded Kong history, saved anybody.*
>
> *Meanwhile, Dixie Kong can **fly** with her hair.*
>
> *The real power couple of Kong Island was always Donkey and Dixie: the muscle and the helicopter. Diddy
> has been gently asked to take a seat on the bench (he brought his own banana), and Donkey Kong Land
> can finally be played the way it was clearly always meant to be played.*

A Game Boy hack of **Donkey Kong Land** (1995) that replaces Diddy Kong with **Dixie Kong**, using her
sprites, animations and **helicopter spin** from **Donkey Kong Land 2** (1996).

| Title | Jump | Helicopter spin | Swim |
|:---:|:---:|:---:|:---:|
| ![Title screen](docs/screenshots/title.png) | ![Dixie jumping](docs/screenshots/jump.png) | ![Dixie gliding with her helicopter spin](docs/screenshots/helicopter.png) | ![Dixie swimming](docs/screenshots/swim.png) |

## What changes

- Dixie replaces Diddy everywhere: walking, running, jumping, swimming, climbing, ropes, nets, getting
  hit, being freed from the DK barrel, the world map, and so on.
- Hold **B** in the air for her **helicopter spin**: a slow, steerable glide, like in Donkey Kong Land 2.
- On the ground, B does her twirl attack instead of Diddy's cartwheel.
- New title screen and game-over screen, and DK coins in Donkey Kong Land 2's style.
- Donkey Kong is unchanged, and so is tag-team play: press SELECT to swap Kongs as usual.

## No game data inside

This repository contains **no copyrighted or proprietary material** from either game: no ROM, no
graphics, no code. It holds only original work:

- `build_dixie.py` and `tools/`: Python that reads both games and builds the hack;
- `data/base.bps`: our own code and tables, as a patch against Donkey Kong Land. Any of the original
  game's bytes it needs are references into your copy, not stored data;
- `data/*.diff`: the pixels we changed in the title screen, the game-over screen and three world-map
  frames, stored as differences from the original pictures in the games;
- `data/manifest.json`: checksums of the supported ROMs and of the expected result.

Every byte of game data in the finished ROM is read from **your own** copies of the two games when you
run the build. **You need legally obtained ROMs of both games**, for example dumped from cartridges you
own. Please don't ask for ROMs, and don't share the built ROM.

## Building

You need **Python 3.8 or newer**. Nothing else: no pip packages, no emulator toolchain.

1. Get this repository (`git clone`, or download it as a ZIP and unpack it).
2. Have your two ROMs ready (any file names, any folder):

   | Game | Header title | SHA-1 |
   |---|---|---|
   | Donkey Kong Land (Game Boy) | `DONKEYKONGLAND95` | `4e6d8f085ca197479d59912c1d58e4f3b40c28ac` |
   | Donkey Kong Land 2 (Game Boy) | `DONKEYKONGLAND 2` | `89cc4f01653a6105ee5c00e10fc65aa1437fd320` |

3. Run, from this folder:

   ```bash
   python3 build_dixie.py "Donkey Kong Land.gb" "Donkey Kong Land 2.gb" -o dkl1_dixie.gb
   ```

   (On Windows: `py build_dixie.py ...`.) This takes a few minutes and ends with:

   ```
   OK  dkl1_dixie.gb  v<version>  sha1 <hash>
   ```

4. Play `dkl1_dixie.gb` in any Game Boy emulator or on a flash cart.

The tool checks your ROMs first and stops with a clear message if they're swapped, a different revision,
or a bad dump. A 512-byte copier header is removed automatically. The result is checked too: it must match
the tested build bit for bit (SHA-1 in `data/manifest.json`), or nothing is written.

### Updating

When a new version comes out, `git pull` (or download the ZIP again) and rerun the same command.

## How it works

1. `data/base.bps` is applied to Donkey Kong Land. It adds our code (Dixie's moves, the helicopter
   spin, swimming and climbing tweaks) and points the animation tables at the space Dixie's frames will use.
2. The generators in `tools/dixie/` read Dixie's frames out of Donkey Kong Land 2, recompose the ones
   Donkey Kong Land needs but Donkey Kong Land 2 never had (popping out of the tornado, net and rope
   swings, crawling), and convert everything to Donkey Kong Land's sprite format.
3. The title screen, game-over screen and world-map frames are rebuilt from the originals in the ROMs
   plus `data/*.diff`, then compressed into the game's own format.
4. Everything is written into the ROM, the header checksums are fixed, and the result is verified.

`--keep DIR` keeps the intermediate files, if you want to see what was generated.

## Disclaimer

This is a non-commercial **fan project**. It is not affiliated with, endorsed by or sponsored by Nintendo,
Rare or any other company or person that holds rights to *Donkey Kong Land*, *Donkey Kong Land 2* or
their characters. *Donkey Kong*, *Donkey Kong Land*, *Diddy Kong* and *Dixie Kong* are trademarks of
their respective owners. No copyrighted game material is distributed here. Building the hack needs your
own legally obtained copies of both games.
