# Headless tests

Each script runs the game without a window (SDL dummy driver), plays through part of it,
prints what happened and saves screenshots into the folder you pass in:

    mkdir -p /tmp/shots
    .venv/bin/python tests/playthrough_all_stages.py /tmp/shots   # all 4 stages, pets, traps, bosses
    .venv/bin/python tests/healing_travel_view.py   /tmp/shots   # medkit, antivenom, plane trip, 3/4 view
    .venv/bin/python tests/bites_and_species.py     /tmp/shots   # every bite type + species galleries
    .venv/bin/python tests/opaque_surfaces.py    /tmp/shots   # no see-through boxes around roadside rocks/bushes (macOS alpha display)
    .venv/bin/python tests/vapor_no_dark_trail.py /tmp/shots   # no black rim on steam, car dust, contrail, clouds, glows
    .venv/bin/python tests/player_name.py        /tmp/shots   # name screen before the game, Dalia calls the player by name
    .venv/bin/python tests/audio.py              /tmp/shots   # sound effects, ambience, music + jingles; writes .wav previews to listen to
    .venv/bin/python tests/english.py            /tmp/shots   # every test above again with the game in English; fails on any untranslated text
