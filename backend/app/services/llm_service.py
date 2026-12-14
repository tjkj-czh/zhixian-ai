"""Archived Flask import names backed by the shared lyrics service."""
from .lyrics_service import generate as generate_lyrics, revise as revise_lyrics

__all__ = ["generate_lyrics", "revise_lyrics"]
