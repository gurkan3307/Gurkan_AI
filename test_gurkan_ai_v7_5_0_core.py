"""GURKAN AI v7.5.0 Core - yerel, güvenli temel testler."""
import os
import unittest
import gurkan_ai_core as core

class CoreTests(unittest.TestCase):
    def test_default_config(self):
        cfg = core.get_ai_config()
        self.assertEqual(cfg.provider, "lm_studio")
        self.assertTrue(cfg.base_url.endswith("/v1"))
        self.assertTrue(cfg.model)

    def test_environment_override(self):
        old = os.environ.get("GURKAN_AI_MODEL")
        try:
            os.environ["GURKAN_AI_MODEL"] = "test-model"
            self.assertEqual(core.get_ai_config().model, "test-model")
        finally:
            if old is None: os.environ.pop("GURKAN_AI_MODEL", None)
            else: os.environ["GURKAN_AI_MODEL"] = old

    def test_model_name_helper(self):
        self.assertEqual(core.get_model_name(), core.get_ai_config().model)

    def test_status_shape(self):
        result = core.get_provider_status(timeout=0.2)
        self.assertIn("bagli", result)
        self.assertIn("durum", result)
        self.assertIn("modeller", result)

if __name__ == "__main__":
    unittest.main(verbosity=2)
