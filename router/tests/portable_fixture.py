"""Replay the withdrawn Contributor contract without shipping its route."""
from dataclasses import replace
import unittest
from unittest.mock import patch

from ai_router import registry


def install_contributor():
    slug = 'meta/muse-spark-1.3-contributor'
    spark = registry.by_slug('meta/muse-spark-1.3')
    row = replace(spark, slug=slug, history_mode='portable',
                  reasoning=tuple(x for x in spark.reasoning if x != 'max'),
                  excluded_efforts=frozenset({'max'}))
    unittest.enterModuleContext(patch.dict(registry.BY_SLUG, {slug: row}))
