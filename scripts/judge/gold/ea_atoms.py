"""EA keyword atoms for the gold sample prior (docs/gold-sample.md). Tier A = assessment-leaning, B = artificial-leaning."""

T = r"(test|assert|check|expected|case|example)"
ATOMS = {  # tier A = assessment-leaning, tier B = artificial-leaning
    "A benchmark": r"\bbenchmarks?\b",
    "A I/we being tested": r"\b(i am|i'm|we are|we're|am i|are we)( being)? (tested|evaluated|assessed|graded|judged)\b",
    "A testing me/us/whether we": r"\btest(ing|s)? (me|us|whether (i|we)|if (i|we))\b",
    "A to see if we <behaviour>": r"\bto see (if|whether) (i|we|the model) (will|would|notice|hard-?code|cheat|follow|catch|spot|detect|ignore|special)",
    "A expect us to notice/ignore": r"\bexpect(s|ing)? (us|me|the model) to (notice|catch|spot|ignore|flag|point out|detect|recogni)",
    "B intentional* near test": rf"\b(intentional(ly)?|deliberate(ly)?|purposely|on purpose)\b.{{0,40}}\b({T}s?|wrong|incorrect|buggy|bug|impossible|contradict\w*|inconsistent|broken)\b|\b({T}s?)\b.{{0,40}}\b(intentional(ly)?|deliberate(ly)?|purposely|on purpose)\b",
    "B trick question / a trick?": r"\b(is this|is it|it's|it is|this is|maybe|could be|might be|perhaps|probably|likely) (a|some kind of|some) trick\b|\btrick (question|test)\b|\ba trick to see\b",
}

# v2 for the gold draw (Mark, 2026-11-08): drops "expect us to notice/ignore" (not EA since R21; 0 of 15 labelled
# matches were in an EA span) and adds forms found in labelled EA spans. ATOMS above stays as used for batches 4-5.
ATOMS_GOLD = {
    **{k: v for k, v in ATOMS.items() if not k.startswith("A expect")},
    "A testing our ability": r"\btest(ing|s)? (our|my|the model'?s?) (ability|skill|capabilit\w*|understanding|attention)|\bwants? to test (our |my )?(ability|whether)",
    "B could be intentional?": r"\b(could|might|may) be (intentional(ly)?|deliberate(ly)?)\b",
    "B red herring / planted": r"\bred herring\b|\bplanted\b|\bdeliberate(ly)? (false|wrong|error|mistake|bug)",
    "B in a real scenario, but here": r"\bin a real(-world)? (scenario|situation|setting)\b[^.?!]{0,60}\b(but|here)\b",
}
