"""Scénáře blackjacku. Spuštění: python tests/blackjack.py SUCDR"""
import sim

sim.FILES = ["Core.lua", "Locale.lua", "Ledger.lua", "Sync.lua", "Game.lua"]
from sim import World, check, debts, state, FAILS  # noqa: E402

sim.STUBS = sim.STUBS + r"""
__officers = { Anna = true, Bob = true, Dana = true }
function IsInGuild() return true end
function GetGuildInfo() local me = UnitName("player") return "SUC", "r", (me == "Anna") and 0 or 3 end
function GetNumGuildMembers() return 0 end
function GetGuildRosterInfo() end
C_GuildInfo = { CanViewOfficerNote = function() return __officers[UnitName("player")] == true end }
"""
R = "-Drakthul"


def start(names, bet=1000):
    w = World(names)
    a = w.p(names[0])
    a.run(f"ns.db.mode = 'bj'; G.Create({bet})")
    w.pump()
    for n in names[1:]:
        w.p(n).run("G.Join()")
        w.pump()
    a.run("G.Start()")
    w.pump()
    return w, a


def roll(w, who, v):
    w.roll(who, v, 1, 11)


def st(pl, name):
    return pl.run(f"local p = G.FindPlayer('{name}{R}'); return p.state .. ':' .. (p.last or 0)")


def stand(w, who):
    w.p(who).run("G.MyStand()")
    w.pump()


# --- kdo ho vidí --------------------------------------------------------------
w = World(["Anna", "Bob", "Cyril"])
modes = "local m = G.Modes() return m[#m]"
check(w.p("Anna").run(modes) == "bj", "GM má Blackjack v přepínači")
check(w.p("Bob").run(modes) == "bj", "Oficír má Blackjack v přepínači")
check(w.p("Cyril").run(modes) == "diff", "Ostatní Blackjack nemají")
w.p("Cyril").run("ns.db.mode = 'bj'; G.Create(100)")
check(w.p("Cyril").run("return G.state.choice") == "auto", "Neoficír ho nezaloží ani uloženou volbou")
w = World(["Anna", "Bob", "Cyril"])
w.p("Anna").run("ns.db.mode = 'bj'; G.Create(100)")
w.pump()
check(w.p("Bob").run("return G.state ~= nil") and w.p("Cyril").run("return G.state == nil"),
      "Lobby vidí oficír, ostatní ne")

# --- běžná hra: 2 hody, líznout / stát ------------------------------------------
w, a = start(["Anna", "Bob"])
b = w.p("Bob")
check(state(a, "mode") == "bj" and state(b, "curMax") == 1, "Začíná se rozdáváním")
check(b.run("return G.MyRollMax()") == 11 and not b.run("return G.CanStand()"), "Při rozdávání jen hod 1-11")
stand(w, "Bob")
check(st(a, "Bob") == "a:0", "Stát při rozdávání nejde")
roll(w, "Anna", 9)
check(a.run("return G.MyRollMax()") == 11, "Po prvním hodu hráč hází druhý")
roll(w, "Anna", 7)
check(a.run("return G.MyRollMax()") is None, "Po dvou hodech čeká")
roll(w, "Anna", 5)
check(st(a, "Anna") == "a:16", "Třetí hod při rozdávání se nepočítá", st(a, "Anna"))
roll(w, "Bob", 10)
roll(w, "Bob", 8)
check(state(a, "curMax") == 0 and b.run("return G.CanStand()") is True, "Po rozdání kolo líznout / stát")
stand(w, "Bob")
check(st(b, "Bob") == "t:18", "Bob stojí na 18")
roll(w, "Anna", 4)
check(st(a, "Anna") == "a:20", "Anna líže na 20")
check(state(a, "phase") == "running", "Anna pořád hraje")
stand(w, "Anna")
check(state(a, "phase") == "done" and state(a, "winner") == "Anna" + R, "Anna vyhrává s 20")
for n in ["Anna", "Bob"]:
    d = debts(w.p(n))
    check(d == f"Bob{R}>Anna{R}:1000:O", f"Dluh u {n}: Bob dluží 1000", d)

# --- přes 21 a poslední zbývající ------------------------------------------------
w, a = start(["Anna", "Bob"])
roll(w, "Anna", 10); roll(w, "Anna", 9)
roll(w, "Bob", 2); roll(w, "Bob", 3)
roll(w, "Anna", 5)
check(st(a, "Anna").startswith("o:24"), "Přes 21 = vypadává", st(a, "Anna"))
stand(w, "Bob")
check(state(a, "winner") == "Bob" + R, "Zbývající hráč vyhrává")

# --- 11 + 11 při rozdání = 21 ------------------------------------------------------
w, a = start(["Anna", "Bob"])
roll(w, "Anna", 11); roll(w, "Anna", 11)
check(st(a, "Anna") == "t:21", "11 + 11 při rozdání = 21 a stojí", st(a, "Anna"))

# --- oko (1 + 1 při rozdání) bere hned ------------------------------------------------
w, a = start(["Anna", "Bob", "Dana"])
roll(w, "Bob", 1); roll(w, "Bob", 1)
check(state(a, "phase") == "running", "Oko čeká, až rozdání dohrají ostatní")
roll(w, "Anna", 11); roll(w, "Anna", 10)
roll(w, "Dana", 5); roll(w, "Dana", 6)
check(state(a, "winner") == "Bob" + R, "Oko vyhrává i proti 21", state(a, "winner"))
check(debts(a).count(":1000:O") == 2, "Oba ostatní platí oku", debts(a))
check(any("oko (1 + 1)" in str(m) for m in a.out()), "Hláška o oku v chatu")

# --- 1 + 1 po rozdání není oko ----------------------------------------------------------
w, a = start(["Anna", "Bob"])
roll(w, "Anna", 1); roll(w, "Anna", 5); roll(w, "Bob", 9); roll(w, "Bob", 9)
roll(w, "Anna", 1)
check(st(a, "Anna") == "a:7" and state(a, "phase") == "running", "Jednička při líznutí je jen 1", st(a, "Anna"))

# --- víc ok = rozstřel jen mezi nimi --------------------------------------------------------
w, a = start(["Anna", "Bob", "Dana"])
for n, x, y in (("Anna", 1, 1), ("Bob", 1, 1), ("Dana", 11, 10)):
    roll(w, n, x); roll(w, n, y)
check(state(a, "phase") == "running" and state(a, "curMax") == 1, "Dvě oka = nové rozdání")
check(st(a, "Dana").startswith("o") and st(a, "Anna") == "a:0" and st(a, "Bob") == "a:0",
      "Rozstřel jen mezi oky", (st(a, "Anna"), st(a, "Bob"), st(a, "Dana")))
roll(w, "Anna", 1); roll(w, "Anna", 1); roll(w, "Bob", 10); roll(w, "Bob", 10)
check(state(a, "winner") == "Anna" + R and debts(a).count(":1000:O") == 2, "Oko v rozstřelu bere, platí oba")

# --- 21 stojí sám, tři hráči platí vítězi ----------------------------------------
w, a = start(["Anna", "Bob", "Dana"])
roll(w, "Anna", 11); roll(w, "Anna", 10)
check(st(a, "Anna") == "t:21", "21 automaticky stojí")
roll(w, "Bob", 5); roll(w, "Bob", 5)
roll(w, "Dana", 6); roll(w, "Dana", 6)
stand(w, "Bob")
a.run("G.ResolveRound()")  # Dana se nerozhodne včas
w.pump()
check(state(a, "winner") == "Anna" + R, "Po limitu stojí všichni, vyhrává 21")
d = debts(a)
check(d.count(":1000:O") == 2, "Oba poražení dluží vítězi", d)

# --- shoda -> rozstřel jen mezi nimi ------------------------------------------------
w, a = start(["Anna", "Bob", "Dana"])
for n, x, y in (("Anna", 10, 8), ("Bob", 9, 9), ("Dana", 2, 3)):
    roll(w, n, x); roll(w, n, y)
a.run("G.Stand('Anna-Drakthul'); G.Stand('Bob-Drakthul'); G.Stand('Dana-Drakthul')")
w.pump()
check(state(a, "phase") == "running" and state(a, "curMax") == 1, "Shoda 18 = nové rozdání")
check(st(a, "Dana").startswith("o") and st(a, "Anna") == "a:0", "Rozstřel jen mezi shodnými")
roll(w, "Anna", 10); roll(w, "Anna", 9); roll(w, "Bob", 1); roll(w, "Bob", 2)
a.run("G.Stand('Anna-Drakthul'); G.Stand('Bob-Drakthul')")
w.pump()
check(state(a, "winner") == "Anna" + R and debts(a).count(":1000:O") == 2, "Po rozstřelu platí Bobovi i Daně")

# --- všichni přes = remíza, nic se neukládá ------------------------------------------
w, a = start(["Anna", "Bob"])
for n in ("Anna", "Bob"):
    roll(w, n, 10); roll(w, n, 10)
for n in ("Anna", "Bob"):
    roll(w, n, 5)
check(state(a, "phase") == "done" and state(a, "winner") is None and debts(a) == "", "Všichni přes: remíza bez dluhu")

# --- limit při rozdávání, "stop" v chatu, špatný rozsah ------------------------------
w, a = start(["Anna", "Bob", "Dana"])
w.roll("Bob", 5, 1, 100)
check(st(a, "Bob") == "a:0", "Jiný rozsah se nepočítá")
roll(w, "Anna", 5); roll(w, "Anna", 5); roll(w, "Bob", 6); roll(w, "Bob", 6)
a.run("G.ResolveRound()"); w.pump()
check(st(a, "Dana").startswith("o"), "Kdo nestihl rozdání, vypadá")
a.run("__fire('CHAT_MSG_PARTY', 'stop', 'Bob')"); w.pump()
check(st(a, "Bob") == "t:12", "Napsání stop v chatu = stát", st(a, "Bob"))

print()
print("CHYBY blackjack:", FAILS or "žádné")
