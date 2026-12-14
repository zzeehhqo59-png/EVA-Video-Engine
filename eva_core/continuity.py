"""Deterministic story continuity. Independent of TTS, artwork and genre."""
from dataclasses import dataclass, asdict
from copy import deepcopy
import math

class ContinuityError(ValueError): pass

@dataclass(frozen=True)
class Location:
    kind: str
    ref: str
    slot: str = ""
    x: float = 0
    y: float = 0

@dataclass(frozen=True)
class Actor:
    id: str
    abilities: frozenset
    x: float = 0
    y: float = 0
    altitude: float = 0

@dataclass(frozen=True)
class Prop:
    id: str
    kind: str
    location: Location
    capacity: int = 0
    accepts: tuple = ()
    magical: bool = False

@dataclass(frozen=True)
class Event:
    start: int
    end: int
    actor: str
    action: str
    prop: str = ""
    target: Location = None
    altitude: float = 0

SLOTS={"left_hand","right_hand","waist_left","waist_right","back","chest","ring"}
HANDS={"left_hand","right_hand"}
def valid_number(x):
    return isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x)
def smooth(x): return x*x*(3-2*x)

class Story:
    def __init__(self,actors,props,events=()):
        actors=list(actors);props=list(props)
        self.actors={a.id:a for a in actors};self.props={p.id:p for p in props}
        if len(self.actors)!=len(actors) or len(self.props)!=len(props):raise ContinuityError("Duplicate identity")
        if set(self.actors)&set(self.props):raise ContinuityError("Actor/prop IDs must be distinct")
        for a in actors:
            if not a.id or not all(valid_number(v) for v in (a.x,a.y,a.altitude)) or a.altitude<0 or (a.altitude and "fly" not in a.abilities):
                raise ContinuityError("Invalid actor state")
        for p in props:
            if not p.id or not p.kind or type(p.capacity) is not int or p.capacity<0:raise ContinuityError("Invalid prop")
        self.events=tuple(events)
        self._check(self.props)
        self._compile()
    def _check(self,props):
        occupied=set();counts={}
        for p in props.values():
            l=p.location
            if l.kind=="actor":
                if l.ref not in self.actors or l.slot not in SLOTS:raise ContinuityError("Unknown attachment")
                key=(l.ref,l.slot)
                if key in occupied:raise ContinuityError("Slot already occupied")
                occupied.add(key)
            elif l.kind=="container":
                c=props.get(l.ref)
                if c is None or not c.capacity or (c.accepts and p.kind not in c.accepts):
                    raise ContinuityError("Invalid container")
                counts[c.id]=counts.get(c.id,0)+1
                if counts[c.id]>c.capacity:raise ContinuityError("Container full")
            elif l.kind=="ground":
                if not l.ref or not valid_number(l.x) or not valid_number(l.y):raise ContinuityError("Invalid ground anchor")
            elif l.kind=="floating":
                if l.ref not in self.actors or "telekinesis" not in self.actors[l.ref].abilities:
                    raise ContinuityError("Unlicensed floating prop")
            else:raise ContinuityError("Unknown location")
            visited={p.id};cur=l
            while cur.kind=="container":
                if cur.ref in visited:raise ContinuityError("Container cycle")
                visited.add(cur.ref);cur=props[cur.ref].location
    @staticmethod
    def _held(l,actor):return l.kind=="actor" and l.ref==actor and l.slot in HANDS
    @staticmethod
    def _attached(l,actor):return l.kind=="actor" and l.ref==actor
    def _accessible(self,container,actor,props):
        seen=set();l=container.location
        while l.kind=="container":
            if l.ref in seen:raise ContinuityError("Container cycle")
            seen.add(l.ref);l=props[l.ref].location
        return self._attached(l,actor)
    def _apply(self,e,actors,props):
        a=actors.get(e.actor)
        if not a:raise ContinuityError("Unknown actor")
        if e.action in {"takeoff","land","hover"}:
            if e.prop or e.target is not None or "fly" not in a.abilities:
                raise ContinuityError("Flight is not unlocked")
            z=e.altitude
            if not valid_number(z) or z<0:raise ContinuityError("Invalid altitude")
            if e.action=="takeoff" and not (a.altitude==0 and z>0):raise ContinuityError("Takeoff needs ground and positive altitude")
            if e.action=="land" and not (a.altitude>0 and z==0):raise ContinuityError("Landing needs flight")
            if e.action=="hover" and not (a.altitude>0 and z>0):raise ContinuityError("Hover needs flight")
            actors[a.id]=Actor(a.id,a.abilities,a.x,a.y,z)
            return
        p=props.get(e.prop);dst=e.target
        if not p or not isinstance(dst,Location):raise ContinuityError("Missing prop or destination")
        src=p.location
        if src==dst:raise ContinuityError("No movement")
        held=self._held(src,a.id);target_hand=self._held(dst,a.id)
        if e.action in {"draw","retrieve"}:
            c=props.get(src.ref) if src.kind=="container" else None
            if not c or not self._accessible(c,a.id,props) or not target_hand:
                raise ContinuityError("Retrieve requires an accessible container and free hand")
            if c.magical:raise ContinuityError("Magical container requires summon")
            if (e.action=="draw")!=(c.kind=="sheath"):raise ContinuityError("Wrong container action")
        elif e.action in {"sheathe","store"}:
            c=props.get(dst.ref) if dst.kind=="container" else None
            if not held or not c or not self._accessible(c,a.id,props) or c.magical:
                raise ContinuityError("Store requires a held prop and accessible container")
            if (e.action=="sheathe")!=(c.kind=="sheath"):raise ContinuityError("Wrong container action")
        elif e.action=="equip":
            if not held or not self._attached(dst,a.id) or dst.slot in HANDS:raise ContinuityError("Equip from hand only")
        elif e.action=="unequip":
            if not self._attached(src,a.id) or held or not target_hand:raise ContinuityError("Unequip to hand only")
        elif e.action=="handoff":
            if not held or dst.kind!="actor" or dst.slot not in HANDS or dst.ref==a.id or dst.ref not in actors:
                raise ContinuityError("Handoff needs another actor's hand")
            other=actors[dst.ref]
            if math.hypot(a.x-other.x,a.y-other.y)>100 or abs(a.altitude-other.altitude)>30:raise ContinuityError("Actors too far apart")
        elif e.action=="place":
            if not held or dst.kind!="ground" or a.altitude>0 or math.hypot(a.x-dst.x,a.y-dst.y)>100:raise ContinuityError("Cannot place at that anchor")
        elif e.action=="pick_up":
            if src.kind!="ground" or not target_hand or a.altitude>0 or math.hypot(a.x-src.x,a.y-src.y)>100:raise ContinuityError("Ground prop out of reach")
        elif e.action in {"summon","return_magic"}:
            if "dimension_storage" not in a.abilities:raise ContinuityError("Magic storage not unlocked")
            loc=src if e.action=="summon" else dst
            c=props.get(loc.ref) if loc.kind=="container" else None
            if not c or not c.magical or not self._accessible(c,a.id,props) or not (target_hand if e.action=="summon" else held):
                raise ContinuityError("Magic storage needs an equipped container and hand")
        elif e.action in {"levitate","catch"}:
            if "telekinesis" not in a.abilities:raise ContinuityError("Telekinesis not unlocked")
            if e.action=="levitate" and not (held and dst.kind=="floating" and dst.ref==a.id):raise ContinuityError("Levitate from hand")
            if e.action=="catch" and not (src.kind=="floating" and src.ref==a.id and target_hand):raise ContinuityError("Catch to hand")
        else:raise ContinuityError("Unknown action "+e.action)
        props[p.id]=Prop(p.id,p.kind,dst,p.capacity,p.accepts,p.magical)
        self._check(props)
    def _compile(self):
        actors=dict(self.actors);props=dict(self.props);last=0;self._states=[]
        for e in self.events:
            if type(e.start) is not int or type(e.end) is not int or e.start<last or e.end<=e.start:
                raise ContinuityError("Events must be ordered, non-overlapping and frame-aligned")
            before=(dict(actors),dict(props))
            self._apply(e,actors,props)
            self._states.append((e,before,(dict(actors),dict(props))))
            last=e.end
    def snapshot(self,frame):
        if type(frame) is not int or frame<0:raise ContinuityError("Invalid frame")
        actors=dict(self.actors);props=dict(self.props);transition=None
        for e,(ba,bp),(aa,ap) in self._states:
            if frame>=e.end:actors,props=dict(aa),dict(ap);continue
            if frame>=e.start:
                u=(frame-e.start)/(e.end-e.start)
                transition={"action":e.action,"actor":e.actor,"prop":e.prop,"progress":smooth(u)}
                if e.prop:
                    transition.update({"source":asdict(bp[e.prop].location),"target":asdict(ap[e.prop].location),
                                       "phase":"reach" if u<.25 else "transfer" if u<.85 else "settle"})
                else:
                    a0,a1=ba[e.actor],aa[e.actor]
                    actors[e.actor]=Actor(a0.id,a0.abilities,a0.x,a0.y,a0.altitude+(a1.altitude-a0.altitude)*smooth(u))
                break
            break
        return {"frame":frame,"actors":{k:{**asdict(v),"abilities":sorted(v.abilities)} for k,v in actors.items()},
                "props":{k:asdict(v) for k,v in props.items()},"transition":transition}
    def scene(self,start,end):
        """Export absolute-frame scene boundary snapshots; never reset inventory."""
        if type(start) is not int or type(end) is not int or not 0<=start<end:raise ContinuityError("Invalid scene interval")
        return {"start":self.snapshot(start),"end":self.snapshot(end)}
