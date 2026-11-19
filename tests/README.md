# Headless tests

Each script runs the game without a window (SDL dummy driver), plays through part of it,
prints what happened and saves screenshots into the folder you pass in:

    mkdir -p /tmp/shots
    .venv/bin/python tests/playthrough_all_stages.py /tmp/shots   # all 4 stages, pets, traps, bosses
    .venv/bin/python tests/healing_travel_view.py   /tmp/shots   # medkit, antivenom, plane trip, 3/4 view
    .venv/bin/python tests/bites_and_species.py     /tmp/shots   # every bite type + species galleries
