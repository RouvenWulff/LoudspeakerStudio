"""Additional synthetic construction exercises. See simulation_examples for 26–29."""

import argparse
from dataclasses import replace
from pathlib import Path
from uuid import uuid4

from simulation_examples import example

from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.application.studies import cabinet
from loudspeakerstudio.models.braces import Brace
from loudspeakerstudio.models.cabinet import Cabinet
from loudspeakerstudio.models.enclosure import Mount
from loudspeakerstudio.models.ports import Port


def constructions(number: int) -> ProjectSession:
    source = example(27).project
    d = source.enclosures
    count = {30: 4, 31: 4, 32: 2, 33: 2}[number]
    for i in range(count):
        acoustic = d.variants[1 if number == 33 else 0]
        source = cabinet(replace(source, enclosures=replace(d, selected=acoustic.id)))
        d = source.enclosures
        v, c = d.variant, d.chamber
        assert v and c
        box = Cabinet(
            height=0.530 + i * 0.05,
            width=0.235,
            depth=0.340,
            thickness=0.019,
            recess=0,
            bracing=0,
            crossover=0,
            additional=0,
        )
        room = replace(c.manual(), cabinet=box, volume=None)
        stock = Brace(c.id, "T", 1, (103, 330, 158), 50, width=19)
        braces: tuple[Brace, ...] = ()
        if number == 30:
            title = ("Upper", "Right", "Lower", "Left")[i] + " arm"
            braces = (replace(stock, turn=i, axis=(1, 2, 0, 1)[i]),)
        elif number == 31:
            title = ("Single", "Horizontal split", "Vertical split", "Four windows")[i]
            braces = (
                replace(
                    stock,
                    kind="Window",
                    thickness=19,
                    width=26,
                    radius=8,
                    pattern=("1", "2H", "2V", "4")[i],
                    web=21,
                ),
            )
        elif number == 32:
            title = "Material overlap" if i else "Clear spacing"
            braces = (
                stock,
                replace(stock, id=uuid4(), point=(103, 355 if i else 420, 158)),
            )
        else:
            title = "Taller cabinet" if i else "492 × 197 × 302 mm"
            room = replace(
                room,
                port=Port(
                    diameter_m=0.068, length_m=0.198 if i else 0.158, wall_m=0.003
                ),
            )
        d = d._update(replace(v, name=title, chambers=(room,), braces=braces))
        if number == 33:
            d = d.place(Mount(room.ducts[0][0], "rear", 117, 415))
    return ProjectSession(
        replace(source, enclosures=replace(d, selected=d.variants[-count].id))
    )


def generate(folder: Path) -> dict[int, Path]:
    folder.mkdir(parents=True, exist_ok=True)
    files = {}
    for i, title in enumerate(
        ("T orientations", "Window layouts", "Brace clearance", "Axial and port modes"),
        30,
    ):
        path = folder / f"{i} - {title}.lss"
        if not path.exists():
            constructions(i).save(path)
        files[i] = path
    return files


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    for result in generate(parser.parse_args().output).values():
        print(result)
