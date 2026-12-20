"""Count provider notifications from the real SetView implementation."""
from pathlib import Path
import re

from lupa.lua51 import LuaRuntime

source = (Path(__file__).resolve().parents[2] / "OpenMap/Map/WorldMap.lua").read_text(encoding="utf-8")
body = re.search(r"\nlocal function SetView\(scale, x, y\)\n.*?\nend\n", source, re.S).group()
lua = LuaRuntime(unpack_returned_tuples=True)
lua.execute('''
ns = { Safe = { Finite = function(...) return true end } }
mod, own = {}, {}
function InCombatLockdown() return false end
function Clamp(x, lo, hi) return math.max(lo, math.min(hi, x)) end
function Before() end
function After() end
function Clock() end
function Clocked() end
function Part() end
layouts = 0
function ApplyZoom() layouts = layouts + 1 end
BLOB_PINS = {}
map = { id = 1, count = 0 }
function map:GetMapID() return self.id end
function map:OnCanvasScaleChanged() self.count = self.count + 1 end
function map:EnumeratePinsByTemplate() return function() end end
sc = { width = 800, height = 600, scrollXExtentsMin = 0, scrollXExtentsMax = 1,
       scrollYExtentsMin = 0, scrollYExtentsMax = 1, Child = { scale = 1 } }
function sc.Child:SetScale(s) self.scale = s end
function sc.Child:GetScale() return self.scale end
function sc.Child:GetRect() end
function sc:GetWidth() return self.width end
function sc:GetHeight() return self.height end
function sc:CalculateScrollExtents() end
function sc:SetNormalizedHorizontalScroll(x) self.x = x end
function sc:SetNormalizedVerticalScroll(y) self.y = y end
function sc:MarkAreaTriggersDirty() end
function sc:MarkViewRectDirty() end
''')
lua.execute('local viewSetting, scaleWaiting = false, false\nlocal lastPinView\n' + body + '''
function run(scale, x, y) SetView(scale, x, y) end
function invalidate() lastPinView = nil end
function external() scaleWaiting = true end
''')
run = lua.globals().run
map_ = lua.globals().map
sc = lua.globals().sc
counts = []
for action in [lambda: run(1, .5, .5), lambda: run(1, .3, .7), lambda: run(1, .5, .5),
               lambda: run(2, .5, .5), lambda: setattr(map_, 'id', 2) or run(2, .5, .5),
               lambda: setattr(sc, 'width', 900) or run(2, .5, .5),
               lambda: lua.globals().external() or run(2, .5, .5),
               lambda: lua.globals().invalidate() or run(2, .5, .5)]:
    action()
    counts.append(map_.count)
print('notification counts:', counts)
assert counts == [1, 1, 1, 2, 3, 4, 5, 6], counts
assert sc.x == .5 and sc.y == .5 and sc.Child.scale == 2
assert lua.globals().layouts == 2
# The client can return a rounded child scale. The same request should still be a pan.
lua.execute("function sc.Child:SetScale(s) self.scale = math.floor(s*1000)/1000 end")
run(1.12345, .5, .5)
run(1.12345, .2, .5)
assert map_.count == 7
sc.Child.scale = 1
run(1.12345, .2, .5)
assert map_.count == 8
