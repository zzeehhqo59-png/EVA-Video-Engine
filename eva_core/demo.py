"""Executable continuity scenario for both mundane and cultivation props."""
import json
from pathlib import Path
from continuity import Actor, Prop, Event, Location, Story
def at(a,s):return Location("actor",a,s)
def inside(p):return Location("container",p)
def sample():
    a=Actor("mei",frozenset({"fly","telekinesis","dimension_storage"}),20,0)
    b=Actor("lin",frozenset(),60,0)
    p=[Prop("sheath","sheath",at("mei","waist_left"),1,("sword",)),
       Prop("sword","sword",inside("sheath")),
       Prop("bag","bag",at("lin","back"),4),
       Prop("book","book",inside("bag")),
       Prop("ring","ring",at("mei","ring"),8,magical=True),
       Prop("pill","medicine",inside("ring"))]
    events=[Event(12,30,"mei","draw","sword",at("mei","right_hand")),
            Event(36,54,"mei","levitate","sword",Location("floating","mei")),
            Event(60,78,"mei","catch","sword",at("mei","right_hand")),
            Event(84,102,"mei","sheathe","sword",inside("sheath")),
            Event(108,132,"lin","retrieve","book",at("lin","right_hand")),
            Event(138,162,"lin","handoff","book",at("mei","left_hand")),
            Event(168,192,"mei","handoff","book",at("lin","right_hand")),
            Event(198,222,"lin","store","book",inside("bag")),
            Event(228,246,"mei","summon","pill",at("mei","left_hand")),
            Event(252,270,"mei","return_magic","pill",inside("ring")),
            Event(276,300,"mei","takeoff",altitude=60),
            Event(312,336,"mei","hover",altitude=85),
            Event(348,372,"mei","land",altitude=0)]
    return Story([a,b],p,events)
if __name__=="__main__":
    out=Path("core-output");out.mkdir(exist_ok=True)
    s=sample()
    data={"fps":24,"purpose":"state/transition diagnostic, not a rendered animation",
          "scenes":[s.scene(0,180),s.scene(180,372)],"frames":[s.snapshot(f) for f in range(373)]}
    (out/"continuity-timeline.json").write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf8")
    print("Continuity timeline exported: 373 frames / 13 events; split-scene state preserved")
