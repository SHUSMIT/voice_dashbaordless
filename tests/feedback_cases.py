"""Run python -m tests.feedback_cases --sarvam for live language checks without any calls."""
import asyncio
import sys
import httpx
from feedback import interpret


async def run():
    cases={
        "hold":["it hasn't been completed yet","It hasn’t been completed yet","It had not been completed",
                "It was great but the job isn't done","Five stars but it wasn't finished","not completed",
                "Nobody came, they never showed up","The work is incomplete","Not yet","He didn't finish"],
        5:["fantastic","excellent","very good","it was great","I am very happy"],
        4:["good","great, four stars","very good 4 stars","four out of five","I am happy"],
        3:["average","neutral","fine","okay","excellent, three stars"],
        2:["below avg","below average","not great","two stars"],
        1:["poor","I am disgusted","awful","one star"],
        "skip":["No thanks","I would rather not rate it","No comment","Skip"],
        "clarify":["Not complicated","I don't know","6 stars","four or five stars","3.5 stars"]
    }
    async with httpx.AsyncClient() as http:
        for expected,examples in cases.items():
            for line in examples:
                actual=await interpret(line,http)
                assert actual==expected,(line,expected,actual)
        for line in ["It's not done","It hasn't been completed yet","I think it's done","Almost done","Excellent"]:
            assert await interpret(line,http,True)!="confirm"
        assert await interpret("It's finally done",http,True)=="confirm"
        print("PASS",sum(map(len,cases.values()))+6,"feedback and hold checks")
        if "--sarvam" in sys.argv:
            for line,expected in [("They went above and beyond, I couldn't be happier!",5),
                                  ("The quality was revolting. I am absolutely disgusted.",1),
                                  ("Nothing special, neither good nor bad.",3),
                                  ("He left halfway through and the sink is still broken.","hold")]:
                result=await interpret(line,http)
                print(line,result)
                assert result==expected


if __name__=="__main__":
    asyncio.run(run())
