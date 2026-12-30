# How the images are made

Every scene is modelled in code and rendered with Blender. `hero.py` makes the top loop, `heart.py` sculpts the CardioLens heart, and `projects.py` makes the other scenes. The top of the block follows the weekly contributions in `contributions.json`.

To redraw it with this year's contributions:

```bash
pip install -r scripts/requirements.txt
mkdir -p /tmp/frames
gh api graphql -f query='{user(login:"RishabhRana37"){contributionsCollection{contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}}}}' \
  --jq '.data.user.contributionsCollection.contributionCalendar | {total: .totalContributions, weeks: [.weeks[].contributionDays | map([.date, .contributionCount])]}' > scripts/contributions.json
python -c "from fontTools.ttLib import TTFont; f = TTFont('scripts/fonts/dela-gothic-one.woff2'); f.flavor = None; f.save('/tmp/dela.ttf')"
python -c "from fontTools.ttLib import TTFont; from fontTools.varLib import instancer; f = instancer.instantiateVariableFont(TTFont('scripts/fonts/instrument-sans.woff2'), {'wght': 650}); f.flavor = None; f.save('/tmp/sans.ttf')"
python scripts/hero.py /tmp/frames/hero --font /tmp/dela.ttf
python scripts/hero.py /tmp/frames/still --font /tmp/dela.ttf --still
python scripts/projects.py /tmp/frames --font /tmp/dela.ttf
python scripts/pack.py /tmp/frames
```

Run these one at a time: two renders at once can run out of graphics memory. Frames that already exist are kept, so use an empty folder for each redraw.

The contribution strip (`assets/year.svg`) is separate. `strip.py` draws it, and a workflow updates it every day.
