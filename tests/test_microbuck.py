"""What holds for all the Vishay microBUCK templates."""
import re

import pytest

import sic43x_gen
import sic45x_gen
import sic46x_gen
import sic466_gen


@pytest.mark.parametrize("cls", [sic43x_gen.Buck, sic45x_gen.Buck, sic46x_gen.Buck, sic466_gen.Buck])
def test_designators_are_unique(cls: type) -> None:
    refs = re.findall(r'\(reference "([RCLU]\d+)"\)', cls().schematic())
    assert refs and len(refs) == len(set(refs))
