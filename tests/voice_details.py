"""Regression check for partial caller details. No paid calls or bookings."""
import asyncio
from unittest.mock import AsyncMock, patch
import voice_gateway as voice


async def check():
    state = {"user": "alex"}
    extraction = AsyncMock(side_effect=[
        {"title": "Clean room"}, {}, {"day": "27th", "area": "New York"},
        {"time": "evening", "day": None}, {"pay": 15}, {"pay": 20},
    ])
    with patch.object(voice, "extract", extraction):
        for line in ["Clean my room", "In New York", "On the 27th", "In the evening"]:
            reply = await voice.turn(state, line)
        assert "New York" in extraction.call_args_list[2].args[0]
        assert reply == "Please tell me the budget in rupees."
        assert "Say yes to confirm" in await voice.turn(state, "15 rupees")
        assert state["draft"].pay == 15
        await voice.turn(state, "Actually make it 20 rupees")
        draft = state["draft"]
        assert (draft.title, draft.area, draft.scheduled, draft.pay) == (
            "Clean room", "New York", "27th evening", 20)
    assert voice.price_readback(state,"20 rupees",20)
    assert not voice.price_readback(state,"200 rupees")
    assert not state["draft"] and "pay" not in state["slots"]
    state.update(draft=draft,slots={"pay":20})
    assert not voice.price_readback(state,"20 rupees",200)
    assert not state["draft"]
    print("PASS partial details, empty extraction and price correction")


if __name__ == "__main__":
    asyncio.run(check())
