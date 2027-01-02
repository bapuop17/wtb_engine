"""V110 regression tests: truthful VFX, channel layer (captions/outro/CTA), SFX cue sheet, description safety."""
import copy
import tempfile
import unittest
import wave
from pathlib import Path

import numpy as np
from PIL import Image

from studio import wtb_brand as B
from studio.common import config
from studio.v107_minimal_cinema import (
    V107_ARCHETYPES,
    assign_v107_scene_archetypes,
    render_v107_beat_frame,
    resolve_render_archetype,
)

FACTS = [
    {"id": "F1", "claim": "Nvidia earned 17 billion dollars from China in 2025.", "status": "reported",
     "evidence": [{"source_id": "S1", "quote": "Nvidia earned 17 billion dollars from China in 2025"}]},
    {"id": "F2", "claim": "Lawmakers questioned the chief executive.", "status": "reported",
     "evidence": [{"source_id": "S1", "quote": "lawmakers questioned the chief executive on Tuesday"}]},
    {"id": "F3", "claim": "About 12.5% of revenue came from the region.", "status": "reported",
     "evidence": [{"source_id": "S2", "quote": "about 12.5% of revenue came from the region"}]},
]
DOSSIER = {"topic": "Nvidia and China", "facts": FACTS,
           "sources": [{"id": "S1", "domain": "www.example-news.com", "url": "https://example.com/a", "title": "A", "published": "x", "text": ""},
                       {"id": "S2", "domain": "reuters.com", "url": "https://example.com/b", "title": "B", "published": "x", "text": ""}]}


def beat(i, kind, narration, fact_ids, chapter="One", data=None, headline="Lawmakers turn up the heat", asset=None):
    b = {"id": f"B{i:02d}", "chapter": chapter, "narration": narration, "fact_ids": fact_ids,
         "visual": {"kind": kind, "headline": headline, "reason": "test", "data": data or {}}}
    if asset:
        b["asset"] = asset
    return b


class VerifiedFigureTests(unittest.TestCase):
    def test_figure_must_be_in_evidence(self):
        ev = B.beat_evidence_text({"fact_ids": ["F1"]}, {f["id"]: f for f in FACTS})
        fig = B.find_verified_figure("Nvidia made 17 billion dollars there.", ev)
        self.assertEqual(fig["display"], "$17B")
        self.assertIsNone(B.find_verified_figure("Nvidia made 80 percent of it there.", ev))

    def test_years_are_not_giant_numbers(self):
        self.assertIsNone(B.find_verified_figure("Back in 2025 things changed.", "in 2025"))

    def test_metrics_filtered(self):
        kept = B.verified_metrics([{"value": "$17B"}, {"value": "80%"}, {"value": "N/A"}], "17 billion")
        self.assertEqual(kept, [{"value": "$17B"}])


class SceneDirectorTests(unittest.TestCase):
    def plan(self):
        photo = {"kind": "photo", "path": "x.jpg", "label": "PRESS PHOTO", "creator": "Agency"}
        return [
            beat(1, "footage", "Lawmakers questioned the chief executive on a tense Tuesday.", ["F2"], asset=photo),
            beat(2, "footage", "Nvidia earned 17 billion dollars from China, and that matters.", ["F1"], chapter="Money", asset=photo),
            beat(3, "footage", "Some say 80 percent of chips went there, but nobody proved it.", ["F2"], chapter="Money", asset=photo),
            beat(4, "stat_callout", "The numbers are stark.", ["F1"], chapter="Money",
                 data={"metrics": [{"value": "80%", "label": "Invented"}, {"value": "$17B", "label": "Revenue"}]}),
            beat(5, "evidence", "Here is what the reporting says.", ["F3"], chapter="Money", data={"fact_id": "F3"}),
            beat(6, "photo", "No picture was found for this beat.", ["F2"], chapter="Money"),
            {"id": "B07", "chapter": "Thanks", "narration": "Subscribe.", "fact_ids": ["F1"], "is_outro": True,
             "visual": {"kind": "outro", "headline": "World Talk Brief", "reason": "x", "data": {}}},
        ]

    def test_no_invented_numbers_on_footage(self):
        beats = assign_v107_scene_archetypes(self.plan(), dossier=DOSSIER, assets_resolved=True)
        arch = {b["id"]: b["visual"]["v107_archetype"] for b in beats}
        self.assertIn(arch["B02"], {"giant_counting_number", "tile_flip_matrix", "filmstrip_chapter"})
        self.assertNotIn(arch["B03"], {"giant_counting_number", "tile_flip_matrix", "two_stat_split_screen",
                                       "market_shock_curve", "ranking_bar_race"})
        self.assertEqual(beats[3]["visual"]["v107_metrics"], [{"value": "$17B", "label": "Revenue"}])
        self.assertEqual(arch["B04"], "giant_counting_number")
        self.assertEqual(arch["B05"], "news_evidence_card")
        self.assertIsNone(arch["B07"])

    def test_beats_without_media_never_get_footage_overlays(self):
        beats = assign_v107_scene_archetypes(self.plan(), dossier=DOSSIER, assets_resolved=True)
        self.assertNotIn(beats[5]["visual"]["v107_archetype"],
                         {"spotlight_zoom_frame", "pull_quote_highlight", "filmstrip_chapter", "radar_alert_sweep"})

    def test_render_guard_rejects_fake_data(self):
        self.assertEqual(resolve_render_archetype("market_shock_curve", {"data": {}}, True), "spotlight_zoom_frame")
        self.assertEqual(resolve_render_archetype("tile_flip_matrix", {"data": {}}, False), "kinetic_statement_stack")
        self.assertEqual(resolve_render_archetype("giant_counting_number", {"data": {}}, True), "spotlight_zoom_frame")
        self.assertEqual(resolve_render_archetype("floating_breakdown_bar", {"data": {}}, True), "spotlight_zoom_frame")
        self.assertEqual(resolve_render_archetype("spotlight_zoom_frame", {"data": {}}, False), "kinetic_statement_stack")
        good = {"data": {"points": [{"label": "2023", "value": 1}, {"label": "2024", "value": 2}, {"label": "2025", "value": 3}]}}
        self.assertEqual(resolve_render_archetype("market_shock_curve", good, False), "market_shock_curve")

    def test_every_archetype_renders_with_and_without_media(self):
        bg = (np.random.default_rng(1).random((396, 704, 3)) * 255).astype(np.uint8)
        data = {"points": [{"label": "2023", "value": 1.5}, {"label": "2024", "value": 2.0}, {"label": "2025", "value": -1.0}],
                "metrics": [{"value": "$17B", "label": "Revenue"}, {"value": "12.5%", "label": "Share"}],
                "events": [{"date": "2024", "label": "Start"}, {"date": "2025", "label": "Now"}],
                "steps": ["A", "B", "C"], "nodes": [{"tag": "N1", "title": "A"}, {"tag": "N2", "title": "B"}],
                "left_title": "L", "right_title": "R", "fact_id": "F1"}
        fig = B.find_verified_figure("about 12.5% of revenue", "12.5%")
        for arch in V107_ARCHETYPES:
            for has_bg in (True, False):
                for t in (0.0, 1.1, 4.0):
                    with self.subTest(arch=arch, bg=has_bg, t=t):
                        b = beat(1, "photo", "Nvidia earned 17 billion dollars. Lawmakers reacted.", ["F1"], data=copy.deepcopy(data))
                        b["visual"]["v107_archetype"] = arch
                        b["visual"]["v107_figure"] = fig
                        im = render_v107_beat_frame(b, DOSSIER, t, 6.0, bg if has_bg else None, 640, 360, bg_progress=0.3)
                        self.assertEqual(im.size, (640, 360))


class ChannelLayerTests(unittest.TestCase):
    def test_caption_chunks_use_provider_timings(self):
        audio = {"duration": 3, "timings": [{"text": "Hello", "start": .2, "end": .5}, {"text": "world.", "start": .6, "end": 1.0},
                                            {"text": "Again", "start": 1.5, "end": 2.0}]}
        chunks = B.build_caption_chunks("Hello world. Again", audio)
        self.assertEqual(len(chunks), 2)
        self.assertAlmostEqual(chunks[0]["start"], .2)
        self.assertGreaterEqual(chunks[-1]["show_until"], 3)

    def test_overlays_keep_frame_size(self):
        im = Image.new("RGB", (640, 360), (40, 60, 90))
        chunks = B.build_caption_chunks("A short line of narration for the test.", {"duration": 3, "timings": []})
        for out in (B.draw_long_captions(im, chunks, 1.0), B.draw_channel_bug(im, (245, 158, 11)),
                    B.draw_subscribe_nudge(im, 2.0), B.render_outro_frame(640, 360, 2.0, 10, (245, 158, 11)),
                    B.render_outro_frame(360, 640, 3.0, 10, (245, 158, 11))):
            self.assertIn(out.size, {(640, 360), (360, 640)})
        cta = B.draw_short_cta(Image.new("RGB", (540, 960), (20, 20, 20)), 1.0, 5, (245, 158, 11))
        self.assertEqual(cta.size, (540, 960))

    def test_outro_beat_and_text(self):
        plan = {"style": "think_school", "beats": [beat(1, "photo", "x " * 10, ["F1"])]}
        ob = B.make_outro_beat(plan, DOSSIER, config())
        self.assertTrue(ob["is_outro"])
        self.assertIn("World Talk Brief", ob["narration"])
        self.assertEqual(ob["id"], "B02")
        self.assertIn("World Talk Brief", B.short_cta_text(config()))

    def test_sfx_cue_sheet_is_restrained(self):
        beats = []
        for i in range(12):
            b = beat(i + 1, "footage", "x", ["F1"], chapter=f"C{i // 4}")
            b["duration"] = 8.0
            b["visual"]["v107_archetype"] = "spotlight_zoom_frame"
            beats.append(b)
        beats.append({"id": "B99", "chapter": "Thanks", "is_outro": True, "duration": 12.0,
                      "visual": {"kind": "outro", "v107_archetype": None}})
        ev = B.build_sfx_events(beats)
        whooshes = [e for e in ev if e["kind"] == "whoosh"]
        self.assertLessEqual(len(whooshes), 3)
        self.assertTrue(any(e["kind"] == "riser" for e in ev))
        self.assertEqual(ev[0]["kind"], "impact_boom")

    def test_sfx_stem_written(self):
        from studio.audio_engine import render_sfx_track
        with tempfile.TemporaryDirectory() as td:
            p = render_sfx_track(Path(td) / "fx.wav", 3.0, [{"time": 0.2, "kind": "whoosh", "gain": 0.5}])
            with wave.open(str(p), "rb") as w:
                self.assertEqual(w.getnchannels(), 2)
                self.assertGreater(w.getnframes(), 48000 * 2)

    def test_description_never_raises_on_length(self):
        from studio.publish import description
        plan = {"summary": "S", "title": "T", "beats": []}
        dossier = {"sources": [{"id": f"S{i}", "url": "https://example.com/" + "x" * 300} for i in range(40)]}
        beats = [{"chapter": f"Chapter {i}", "duration": 20} for i in range(5)]
        text = description(plan, dossier, beats, [], "https://example.com/credits", "https://youtu.be/abc", cfg=config())
        self.assertLessEqual(len(text), 4900)
        self.assertIn("Watch the full video", text)
        self.assertNotIn("sub_confirmation=1", text)
        self.assertIn("World Talk Brief", text)

    def test_visual_gate_ignores_branding_beats(self):
        from studio.quality import visual_gate
        beats = [{"duration": 30, "asset": {"kind": "footage", "license": "CC0"}},
                 {"duration": 30, "asset": {"kind": "photo", "license": "CC0"}},
                 {"duration": 60, "is_outro": True}]
        self.assertTrue(visual_gate(beats, config())["passed"])


if __name__ == "__main__":
    unittest.main()
