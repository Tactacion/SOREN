"""Unit tests for models.py (plain dataclasses, no validation)."""
from models import Scene, Video


def test_scene_cleans_up_previous_by_default():
    s = Scene(id=1, title="Intro", narration="Hello", visual_instructions="Fade in title")
    assert s.cleanup_previous is True


def test_videos_do_not_share_a_scene_list():
    """default_factory=list: appending to one video's scenes must not affect another's."""
    a, b = Video(1, "A", "dark"), Video(2, "B", "light")
    a.scenes.append(Scene(1, "t", "n", "v"))
    assert b.scenes == []


def test_dataclass_equality_compares_fields():
    assert Scene(1, "t", "n", "v") == Scene(1, "t", "n", "v")
    assert Scene(1, "t", "n", "v") != Scene(1, "t", "n", "v", cleanup_previous=False)
