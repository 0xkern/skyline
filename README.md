# skyline

A free skill for Claude Code. You name a place, it builds a 3D page of that district that you can turn with the mouse.

![Burj Khalifa district at night, built by the skill](docs/burj-night.jpg)

One address, landmark or district name in. One folder out, with a page that opens in any browser and works offline. The page plays a short film first (the place is found, the buildings rise, night falls, the camera flies down the main street) and then the camera is yours.

Everything on the page comes from OpenStreetMap. Nothing is drawn by hand.

There is a second page in here too: it puts your photo on the windows of your city. It needs no install, see right below.

## Your photo on the windows of your city

![One portrait on the windows of New York, seen from three places](docs/photo-on-windows.jpg)

One window is one pixel. From one point in the sky the lit windows add up to your picture. Fly away from that point and they are just city lights again.

1. Open [my-city-screen.html](my-city-screen.html), press the download button, then open the file in your browser.
2. Type a landmark or a full address and press **Build**. The page loads the real buildings around it and tries 216 points in the sky.
3. Choose a photo, or type a name.

Then play with it:

- **Fly away** moves you off the point until the picture falls apart. Drag to look around, double click to come back
- **3, 2, 1** counts down on the windows
- **Save picture** gives you a PNG

Dense districts with tall buildings work best. With the same portrait, 84% of the picture landed on walls around Raffles Place in Singapore, 78% around the Empire State Building in New York and 52% on Gangnam-daero in Seoul (measured once each, December 2026).

A street name alone can land on any part of the street. Use a landmark or a house number.

## Install the skill

macOS and Linux:

```bash
git clone https://github.com/0xkern/skyline ~/.claude/skills/skyline
```

Windows (PowerShell):

```powershell
git clone https://github.com/0xkern/skyline "$env:USERPROFILE\.claude\skills\skyline"
```

Start a new Claude Code session after that. The only requirement is Python 3.8 or newer. No packages are installed.

## Use

Ask in plain words:

```text
Build a 3D page of the Burj Khalifa district with the skyline skill
```

Claude finds the place, shows you the point on the map, waits for your yes, then builds the page and tells you what the map had.

Or run the script yourself:

```bash
python ~/.claude/skills/skyline/scripts/city.py "Burj Khalifa, Dubai" --find
```

```bash
python ~/.claude/skills/skyline/scripts/city.py "Burj Khalifa, Dubai" --half=850
```

The page lands in `./skyline-out/<place>/index.html`.

| Flag | What it does |
|---|---|
| `--find` | look the place up and print the point, build nothing |
| `--half=N` | metres around the point, 250 to 900, default 500 |
| `--brand=TEXT` | the small text in the corner; `--brand=` removes it |
| `--out=DIR` | where the page goes |
| `--fresh` | ask the map again instead of using the saved answers |

## On the page

- the film plays once, a click skips it
- drag to turn, scroll to zoom, right-drag or shift-drag to move
- NIGHT / DAY, SPIN and REPLAY buttons (keys `n`, `s`, `r`)
- add `?x=day` or `?x=night` to the address to skip the film

The output folder is self-contained: send it to someone or put it on any static host. Keep `index.html`, `three-kit.js` and `data.js` together.

## What the script prints

This is the report for "Burj Khalifa, Dubai" at 850 m, from map data loaded in November 2026:

```text
AREA      850 m around the point, 2.89 km2
BUILDINGS 368 on the map, drawn as 480 3D shapes
STREETS   13 named, 373 segments
PARKS     4
HEIGHTS   135 from the height on the map, 28 from the floor count, 205 with neither (drawn as a plain mid-rise, 14 to 36 m)
TALLEST   828.0 m
MAIN      Burj Khalifa, 828.0 m
```

Read the HEIGHTS line before you show a page to anyone. Here more than half of the heights are defaults.

## Limits

- Heights: the height on the map if there is one, else floors × 3.4 m + 2 m, else a plain 14 to 36 m block.
- Buildings are their outlines pushed up, with flat roofs and drawn windows. A lattice tower comes out as a block.
- The map can be wrong or out of date.
- The ground is flat. Water is not drawn in this version.
- It is a fast first version of a place. It is not a survey and not a studio render.

## What it sends out

The skill sends two requests per place, nothing else:

1. the place text you typed, to `nominatim.openstreetmap.org` (the lookup)
2. one bounding box, to a public Overpass API server (the district)

Both answers are saved in the output folder and reused, so building the same place again sends nothing. If the map server is busy the script tries two public mirrors once each, then stops and tells you. It does not retry in a loop. Please keep it that way: these servers are free and shared.

The page it builds makes no network requests.

`my-city-screen.html` asks the same free services from your browser each time you press Build: the place text goes to Nominatim, the point and a radius of 750 m go to an Overpass server (one mirror if the first is busy). Your photo and the name you type stay in the browser.

## Tested

Built and opened for three places (Burj Khalifa in Dubai, the Eiffel Tower in Paris, 350 5th Ave in New York) on Windows with Python 3.13 and Chromium 153. Not tested on macOS, Linux, Safari or Firefox yet. If something breaks there, open an issue.

`my-city-screen.html`: opened from the disk in Chrome on Windows and built for 17 cities. It needs WebGL 2. Not tested on phones, Safari or Firefox yet. Buildings without a height on the map get a guess, and the page prints how many.

## Licence and credits

- Code: MIT, see [LICENSE](LICENSE).
- Bundled three.js r186 and the meshoptimizer decoder: MIT, see [NOTICE.md](NOTICE.md).
- Map data © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors, ODbL. The credit line is printed on every page. Keep it there.

Made by [@0x_kern](https://x.com/0x_kern).
