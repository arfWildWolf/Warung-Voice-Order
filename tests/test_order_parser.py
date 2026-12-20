import unittest

from order_parser import (
    normalize_transcript,
    parse_order,
    snap_transcript,
    transcript_segments,
)


class ParseOrderTests(unittest.TestCase):
    def test_extracts_multiple_items_and_digit_quantities(self):
        self.assertEqual(
            parse_order("dua nasi goreng dan 3 es teh"),
            [
                {"item": "nasi goreng", "quantity": 2},
                {"item": "es teh", "quantity": 3},
            ],
        )

    def test_defaults_quantity_to_one(self):
        self.assertEqual(
            parse_order("saya pesan bakso"),
            [{"item": "bakso", "quantity": 1}],
        )

    def test_combines_repeated_items(self):
        self.assertEqual(
            parse_order("dua bakso dan satu bakso"),
            [{"item": "bakso", "quantity": 3}],
        )

    def test_unrecognized_words_do_not_create_an_order(self):
        self.assertEqual(parse_order("selamat siang"), [])
        self.assertEqual(snap_transcript("selamat siang"), "")

    def test_normalizes_joined_menu_words_enclitics_and_number_prefixes(self):
        self.assertEqual(
            normalize_transcript("Seporsi nasigorengnya, dua belas bakso"),
            "1 nasigoreng 12 bakso",
        )
        self.assertEqual(
            parse_order("seporsi nasigorengnya"),
            [{"item": "nasi goreng", "quantity": 1}],
        )

    def test_cancellation_removes_the_item_from_the_cart(self):
        for command in ("gajadi", "batal", "cancel"):
            with self.subTest(command=command):
                self.assertEqual(
                    parse_order(f"dua nasi goreng, {command} nasi gorengnya"),
                    [],
                )

    def test_decrement_and_exact_quantity_update_cart(self):
        self.assertEqual(
            parse_order("empat bakso, bakso kurang dua"),
            [{"item": "bakso", "quantity": 2}],
        )
        self.assertEqual(
            parse_order("dua nasi goreng, nasi goreng 3 aja"),
            [{"item": "nasi goreng", "quantity": 3}],
        )
        self.assertEqual(
            parse_order("dua nasi goreng, nasi goreng 3 doang"),
            [{"item": "nasi goreng", "quantity": 3}],
        )

    def test_exact_quantity_modifier_works_before_or_after_menu_item(self):
        self.assertEqual(
            parse_order("lima nasi goreng, dua aja nasi goreng"),
            [{"item": "nasi goreng", "quantity": 2}],
        )
        self.assertEqual(
            parse_order("lima nasi goreng, dua nasi goreng aja"),
            [{"item": "nasi goreng", "quantity": 2}],
        )
        self.assertEqual(
            transcript_segments("dua aja nasi goreng"),
            [{"text": "2 aja nasi goreng", "intent": "set_exact"}],
        )
        self.assertEqual(
            transcript_segments("dua nasi goreng aja"),
            [{"text": "2 nasi goreng aja", "intent": "set_exact"}],
        )

    def test_segments_and_cart_stay_consistent_across_comma_clauses(self):
        self.assertEqual(
            transcript_segments("empat bakso, kurang dua"),
            [{"text": "4 bakso", "intent": "add"}],
        )
        self.assertEqual(
            parse_order("empat bakso, kurang dua"),
            [{"item": "bakso", "quantity": 4}],
        )
        self.assertEqual(
            transcript_segments("dua nasi goreng, batal"),
            [{"text": "2 nasi goreng", "intent": "add"}],
        )
        self.assertEqual(
            parse_order("dua nasi goreng, batal"),
            [{"item": "nasi goreng", "quantity": 2}],
        )

    def test_decrement_removes_item_when_quantity_reaches_zero(self):
        self.assertEqual(
            parse_order("bakso kurang satu"),
            [],
        )

    def test_snapper_discards_chatter_but_keeps_menu_and_order_commands(self):
        self.assertEqual(
            snap_transcript("tolong nasi gorengnya tiga aja bungkus ya"),
            "nasi goreng 3 aja bungkus ya",
        )

    def test_fuzzy_matching_handles_unlisted_spelling_errors(self):
        self.assertEqual(
            parse_order("ayam keprek dua nasi gorang"),
            [
                {"item": "ayam geprek", "quantity": 1},
                {"item": "nasi goreng", "quantity": 2},
            ],
        )

    def test_trailing_cancellation_does_not_consume_the_next_order_item(self):
        self.assertEqual(
            parse_order("nasi gorengnya ga jadi deh pesan kopi"),
            [{"item": "kopi", "quantity": 1}],
        )

    def test_fuzzy_matching_rejects_generic_words_and_non_menu_items(self):
        self.assertEqual(parse_order("tahu goreng dan pisang goreng"), [])
        self.assertEqual(parse_order("mesti cepat ya"), [])

    def test_recovers_ayam_geprek_and_ignores_canceled_items(self):
        transcript = (
            "Halo aku mau ada nasi goreng ayam keprek satu "
            "Never mind the nasi goreng No nasi goreng est kopi "
            "ayam geprek Okay thank you"
        )
        self.assertEqual(
            parse_order(transcript),
            [
                {"item": "ayam geprek", "quantity": 2},
                {"item": "kopi", "quantity": 1},
            ],
        )

    def test_recognizes_quantity_after_menu_item(self):
        self.assertEqual(
            parse_order("ayam geprek satu dan kopi satu"),
            [
                {"item": "ayam geprek", "quantity": 1},
                {"item": "kopi", "quantity": 1},
            ],
        )

    def test_segments_group_menu_items_with_command_tokens_and_intents(self):
        self.assertEqual(
            transcript_segments(
                "mie goreng 3 aja gajadi nasi goreng, "
                "soto ayam, es teh 2, bakso kurang 1"
            ),
            [
                {"text": "mie goreng 3 aja", "intent": "set_exact"},
                {"text": "gajadi nasi goreng", "intent": "remove_all"},
                {"text": "soto ayam", "intent": "add"},
                {"text": "es teh 2", "intent": "add"},
                {"text": "bakso kurang 1", "intent": "decrement"},
            ],
        )

    def test_exact_quantity_belongs_to_previous_item_before_next_cancellation(self):
        self.assertEqual(
            parse_order("mie goreng 3 aja gajadi ayam geprek"),
            [{"item": "mie goreng", "quantity": 3}],
        )

    def test_recovers_full_browser_transcript_and_assigns_quantities_once(self):
        self.assertEqual(
            parse_order("aku mau nasi goreng ayam gumpur keprek sati ayam 5 ST2 kopi 1"),
            [
                {"item": "nasi goreng", "quantity": 1},
                {"item": "ayam geprek", "quantity": 1},
                {"item": "sate ayam", "quantity": 5},
                {"item": "es teh", "quantity": 2},
                {"item": "kopi", "quantity": 1},
            ],
        )

    def test_recovers_latest_browser_transcript_and_honors_indonesian_cancellation(self):
        self.assertEqual(
            parse_order(
                "gue mau satu nasi goreng, satu emge break 5 sati ayam "
                "2 st satu kopi enggak usah nasi goreng nya deh"
            ),
            [
                {"item": "ayam geprek", "quantity": 1},
                {"item": "sate ayam", "quantity": 5},
                {"item": "es teh", "quantity": 2},
                {"item": "kopi", "quantity": 1},
            ],
        )

    def test_recovers_latest_amg_and_sati_am_transcript(self):
        self.assertEqual(
            parse_order(
                "gua mau satu AMG Prek nasi goreng 5 sati AM kopi ga jadi nasi goreng"
            ),
            [
                {"item": "ayam geprek", "quantity": 1},
                {"item": "sate ayam", "quantity": 5},
                {"item": "kopi", "quantity": 1},
            ],
        )

    def test_recovers_items_and_trailing_cancellation_from_current_transcript(self):
        self.assertEqual(
            parse_order(
                "1 ayam keperek, 5 sati ayam, 1 kopi, nasi goreng, es teh, "
                "nasi gorengnya ga jadi"
            ),
            [
                {"item": "ayam geprek", "quantity": 1},
                {"item": "sate ayam", "quantity": 5},
                {"item": "kopi", "quantity": 1},
                {"item": "es teh", "quantity": 1},
            ],
        )

    def test_se_prefix_splitter_rejects_non_menu_words_below_threshold(self):
        self.assertEqual(normalize_transcript("segoreng dua bakso"), "segoreng 2 bakso")
        self.assertEqual(
            parse_order("segoreng dua bakso"),
            [{"item": "bakso", "quantity": 2}],
        )
        self.assertEqual(normalize_transcript("sebakso"), "1 bakso")
        self.assertEqual(
            parse_order("sebakso"),
            [{"item": "bakso", "quantity": 1}],
        )

    def test_pre_item_exact_modifier_does_not_leak_into_previous_segment(self):
        transcript = "lima nasi goreng dua aja nasi goreng"
        self.assertEqual(
            parse_order(transcript),
            [{"item": "nasi goreng", "quantity": 2}],
        )
        self.assertEqual(
            transcript_segments(transcript),
            [
                {"text": "5 nasi goreng", "intent": "add"},
                {"text": "2 aja nasi goreng", "intent": "set_exact"},
            ],
        )

    def test_trailing_cancellation_with_aja_cancels_previous_item_and_keeps_next(self):
        transcript = "nasi goreng gajadi aja pesan kopi"
        self.assertEqual(
            parse_order(transcript),
            [{"item": "kopi", "quantity": 1}],
        )
        self.assertEqual(
            transcript_segments(transcript),
            [
                {"text": "nasi goreng gajadi aja", "intent": "remove_all"},
                {"text": "kopi", "intent": "add"},
            ],
        )

    def test_prefix_cancellation_does_not_duplicate_quantity_or_modifier_in_segments(self):
        self.assertEqual(
            transcript_segments("gajadi dua nasi goreng"),
            [{"text": "gajadi 2 nasi goreng", "intent": "remove_all"}],
        )
        self.assertEqual(
            transcript_segments("gajadi dua aja nasi goreng"),
            [{"text": "gajadi 2 aja nasi goreng", "intent": "remove_all"}],
        )
        self.assertEqual(
            transcript_segments("nasi goreng gajadi dua kopi"),
            [
                {"text": "nasi goreng", "intent": "add"},
                {"text": "gajadi 2 kopi", "intent": "remove_all"},
            ],
        )

    def test_trailing_cancel_aja_followed_by_next_item_exact_quantity(self):
        transcript = "nasi goreng gajadi aja dua aja kopi"
        self.assertEqual(
            parse_order(transcript),
            [{"item": "kopi", "quantity": 2}],
        )
        self.assertEqual(
            transcript_segments(transcript),
            [
                {"text": "nasi goreng gajadi aja", "intent": "remove_all"},
                {"text": "2 aja kopi", "intent": "set_exact"},
            ],
        )

    def test_next_item_exact_modifier_does_not_flip_prefix_cancellation(self):
        transcript = "nasi goreng 2 aja gajadi 3 aja ayam geprek"
        self.assertEqual(
            parse_order(transcript),
            [{"item": "nasi goreng", "quantity": 2}],
        )
        self.assertEqual(
            transcript_segments(transcript),
            [
                {"text": "nasi goreng 2 aja", "intent": "set_exact"},
                {"text": "gajadi 3 aja ayam geprek", "intent": "remove_all"},
            ],
        )
        self.assertEqual(
            parse_order("lima nasi goreng gajadi dua aja kopi"),
            [{"item": "nasi goreng", "quantity": 5}],
        )
        self.assertEqual(
            transcript_segments("lima nasi goreng gajadi dua aja kopi"),
            [
                {"text": "5 nasi goreng", "intent": "add"},
                {"text": "gajadi 2 aja kopi", "intent": "remove_all"},
            ],
        )

    def test_post_cancellation_aja_does_not_force_set_exact_on_previous_item(self):
        self.assertEqual(
            parse_order("lima nasi goreng, nasi goreng gajadi dua aja kopi"),
            [{"item": "nasi goreng", "quantity": 6}],
        )
        self.assertEqual(
            transcript_segments("nasi goreng gajadi dua aja kopi"),
            [
                {"text": "nasi goreng", "intent": "add"},
                {"text": "gajadi 2 aja kopi", "intent": "remove_all"},
            ],
        )
        self.assertEqual(
            parse_order("lima nasi goreng, nasi goreng 2 gajadi 3 aja kopi"),
            [{"item": "nasi goreng", "quantity": 7}],
        )
        self.assertEqual(
            transcript_segments("nasi goreng 2 gajadi 3 aja kopi"),
            [
                {"text": "nasi goreng 2", "intent": "add"},
                {"text": "gajadi 3 aja kopi", "intent": "remove_all"},
            ],
        )

    def test_pre_item_kurang_decrements_and_emits_decrement_bubble(self):
        self.assertEqual(parse_order("kurang satu bakso"), [])
        self.assertEqual(
            transcript_segments("kurang satu bakso"),
            [{"text": "kurang 1 bakso", "intent": "decrement"}],
        )
        self.assertEqual(
            parse_order("nasi goreng tiga, kurang satu nasi goreng"),
            [{"item": "nasi goreng", "quantity": 2}],
        )
        self.assertEqual(
            parse_order("empat bakso kurang satu bakso"),
            [{"item": "bakso", "quantity": 3}],
        )
        self.assertEqual(
            transcript_segments("empat bakso kurang satu bakso"),
            [
                {"text": "4 bakso", "intent": "add"},
                {"text": "kurang 1 bakso", "intent": "decrement"},
            ],
        )
        self.assertEqual(
            parse_order("empat bakso, kurang bakso"),
            [{"item": "bakso", "quantity": 3}],
        )
        self.assertEqual(
            transcript_segments("empat bakso, kurang bakso"),
            [
                {"text": "4 bakso", "intent": "add"},
                {"text": "kurang bakso", "intent": "decrement"},
            ],
        )

    def test_taste_kurang_does_not_decrement_the_next_item(self):
        self.assertEqual(
            parse_order("nasi goreng kurang pedas es teh"),
            [
                {"item": "nasi goreng", "quantity": 1},
                {"item": "es teh", "quantity": 1},
            ],
        )
        self.assertEqual(
            parse_order("satu nasi goreng kurang pedas satu es teh"),
            [
                {"item": "nasi goreng", "quantity": 1},
                {"item": "es teh", "quantity": 1},
            ],
        )
        self.assertEqual(
            parse_order("dua es teh kurang manis satu bakso"),
            [
                {"item": "es teh", "quantity": 2},
                {"item": "bakso", "quantity": 1},
            ],
        )
        self.assertEqual(
            transcript_segments("nasi goreng kurang pedas es teh"),
            [
                {"text": "nasi goreng", "intent": "add"},
                {"text": "es teh", "intent": "add"},
            ],
        )

    def test_inline_shorthand_keeps_aja_and_bare_makan_is_not_snapped(self):
        self.assertEqual(
            parse_order("st2 aja"),
            [{"item": "es teh", "quantity": 2}],
        )
        self.assertEqual(
            transcript_segments("st2 aja"),
            [{"text": "es teh 2 aja", "intent": "set_exact"}],
        )
        self.assertEqual(
            snap_transcript("aku mau makan siang nasi goreng satu ya"),
            "nasi goreng 1 ya",
        )
        self.assertEqual(
            snap_transcript("nasi goreng satu makan sini"),
            "nasi goreng 1 makan sini",
        )


if __name__ == "__main__":
    unittest.main()
