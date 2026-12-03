"""Placení dluhů poštou (0.14.0). Spuštění: python tests/mail.py SUCDR"""
import sim

sim.STUBS = sim.STUBS + r"""
__money = 10^9 * 10000
function GetMoney() return __money end
__inbox = {}      -- { sender =, subject =, money =, cod =, returned =, gm = }
function GetInboxNumItems() return #__inbox end
function GetInboxHeaderInfo(i)
  local m = __inbox[i]
  if not m then return end
  return nil, nil, m.sender, m.subject, m.money, m.cod or 0, 30, 0, false, m.returned or false, false, true, m.gm or false
end
__sendMoney = 0
function GetSendMailMoney() return __sendMoney end
__mailsent = {}
function SendMail(r, s) __mailsent[#__mailsent + 1] = { r, s, __sendMoney } end
function TakeInboxMoney() end
function AutoLootMailItem() end
function hooksecurefunc(name, fn)
  local orig = _G[name]
  _G[name] = function(...) orig(...); fn(...) end
end
local function eb() local o = { t = "" } function o:SetText(t) self.t = t end function o:GetText() return self.t end return o end
SendMailNameEditBox, SendMailSubjectEditBox = eb(), eb()
SendMailMoney = {}
function MoneyInputFrame_SetCopper(f, c) f.copper = c; __sendMoney = c end
SendMailSendMoneyButton = { SetChecked = function(s, v) s.v = v end }
SendMailCODButton = { SetChecked = function(s, v) s.v = v end }
function MailFrameTab_OnClick(_, tab) __mailtab = tab end
__confirms = {}
function InitiateTrade(u) __traded = u end
"""
from sim import World, check, FAILS  # noqa: E402

R = "-Drakthul"


def setup():
    w = World(["Anna", "Bob", "Cyril"])
    for n in ("Anna", "Bob"):
        pl = w.p(n)
        pl.run("""
            ns.UI = { Confirm = function(t, b) __confirms[#__confirms + 1] = { t = t, b = b } end }
            ns.db.debts['g1:Bob-Drakthul'] = { id = 'g1:Bob-Drakthul', game = 'g1', from = 'Bob-Drakthul',
                to = 'Anna-Drakthul', amount = 5000, time = 1 }
            ns.db.remind = true
        """)
        pl.out()
    return w


def debt(pl):
    return pl.run("local d = ns.db.debts['g1:Bob-Drakthul'] return (d.paid and 'paid' or 'open') .. ':' .. (d.partial or 0)")


def paid_sent(pl):
    return pl.run("local n = 0 for _, m in ipairs(__sent) do if m[1] == 'PAID' then n = n + 1 end end return n")


def confirm(pl, button):
    """Klikne na tlačítko posledního okna UI.Confirm (1 = Započítat, 2 = Ne)."""
    pl.run(f"local c = __confirms[#__confirms]; local fn = c.b[{button}][2]; __confirms = {{}}; if fn then fn() end")


# --- dlužník u schránky: připomínka, vyplnění dopisu, odeslání ------------------------
w = setup()
b = w.p("Bob")
b.run("L.Pay('Anna-Drakthul')")
check(b.run("return __mailtab") is None and b.run("return __traded") is not None, "Bez schránky trade, ne dopis")
b.run("__fire('MAIL_SHOW')")
out = b.out()
check(any("Dlužíš celkem 5000g" in str(m) for m in out), "U schránky připomínka dluhu", out)
b.run("L.Pay('Anna-Drakthul')")
check(b.run("return __mailtab") == 2, "Zaplatit přepne na Odeslat")
check(b.run("return SendMailNameEditBox:GetText()") == "Anna", "Příjemce vyplněn")
check(b.run("return SendMailSubjectEditBox:GetText()") == "SUCDR dluh 5000g", "Předmět se značkou (ASCII)")
check(b.run("return __sendMoney") == 5000 * 10000, "Vyplněno 5000g")
check(b.run("return SendMailSendMoneyButton.v == true and SendMailCODButton.v == false"), "Posílá goldy, ne dobírku")
check(debt(b) == "open:0", "Dokud se neodešle, nic se nemění")
b.run("SendMail(SendMailNameEditBox:GetText(), SendMailSubjectEditBox:GetText(), '')")
b.run("__fire('MAIL_SEND_SUCCESS')")
check(debt(b) == "paid:0", "Po odeslání je dluh u dlužníka zaplacen", debt(b))
check(paid_sent(b) == 0, "Dlužník PAID nerozesílá")
check(any("poštou" in str(m) for m in b.out()), "Hláška zaplaceno poštou")

# --- neúspěšné odeslání ----------------------------------------------------------------
w = setup()
b = w.p("Bob")
b.run("__fire('MAIL_SHOW'); L.Pay('Anna-Drakthul'); SendMail('Anna', SendMailSubjectEditBox:GetText(), '')")
b.run("__fire('MAIL_FAILED'); __fire('MAIL_SEND_SUCCESS')")
check(debt(b) == "open:0", "MAIL_FAILED = nic se nezapočítá")

# --- vlastní dopis bez značky: zeptá se ---------------------------------------------------
w = setup()
b = w.p("Bob")
b.run("__fire('MAIL_SHOW'); __sendMoney = 2000 * 10000; SendMail('anna', 'za konvice', ''); __fire('MAIL_SEND_SUCCESS')")
check(b.run("return #__confirms") == 1, "Dopis bez značky: dotaz (jméno malými písmeny)")
confirm(b, 1)
check(debt(b) == "open:2000", "Započítat = částečná platba 2000", debt(b))
b.run("__sendMoney = 500 * 10000; SendMail('Anna', 'jine', ''); __fire('MAIL_SEND_SUCCESS')")
confirm(b, 2)
check(debt(b) == "open:2000", "Ne = nic se nemění", debt(b))
b.run("__sendMoney = 500 * 10000; SendMail('Cyril', 'SUCDR dluh 500g', ''); __fire('MAIL_SEND_SUCCESS')")
check(b.run("return #__confirms") == 0 and debt(b) == "open:2000", "Dopis někomu, komu nedlužím, se ignoruje")

# --- věřitel vybere dopis se značkou ------------------------------------------------------
w = setup()
a = w.p("Anna")
a.run("""
    __inbox = {
        { sender = 'Bob', subject = 'SUCDR dluh 3000g', money = 3000 * 10000 },
        { sender = 'Bob', subject = 'SUCDR dluh 5000g', money = 9000 * 10000, cod = 100 },
        { sender = 'Bob', subject = 'SUCDR dluh 5000g', money = 5000 * 10000, returned = true },
    }
    __fire('MAIL_SHOW')
""")
a.run("TakeInboxMoney(2); __fire('PLAYER_MONEY'); TakeInboxMoney(3); __money = __money + 5000 * 10000; __fire('PLAYER_MONEY')")
check(debt(a) == "open:0", "Dobírka a vrácený dopis se nepočítají", debt(a))
a.run("TakeInboxMoney(1); __fire('PLAYER_MONEY')")
check(debt(a) == "open:0", "Dokud goldy nepřijdou, nic")
a.run("__money = __money + 3000 * 10000; __fire('PLAYER_MONEY')")
check(debt(a) == "open:3000", "Vybráno 3000 = částečná platba", debt(a))
a.run("""__inbox = { { sender = 'Bob', subject = 'SUCDR dluh 2000g', money = 2000 * 10000 } }
         __fire('MAIL_INBOX_UPDATE'); AutoLootMailItem(1); __money = __money + 2000 * 10000; __fire('PLAYER_MONEY')""")
check(debt(a) == "paid:3000", "Otevřít vše (AutoLoot) doplatí dluh", debt(a))
check(paid_sent(a) == 2, "Věřitel rozešle PAID (skupina + guilda)", paid_sent(a))

# --- věřitel: dopis bez značky = dotaz --------------------------------------------------------
w = setup()
a = w.p("Anna")
a.run("""__inbox = { { sender = 'Bob', subject = 'mats', money = 5000 * 10000 },
                     { sender = 'Cyril', subject = 'hi', money = 100 * 10000 } }
         __fire('MAIL_SHOW')
         TakeInboxMoney(2); __money = __money + 100 * 10000; __fire('PLAYER_MONEY')""")
check(a.run("return #__confirms") == 0, "Goldy od hráče bez dluhu: žádný dotaz")
a.run("TakeInboxMoney(1); __money = __money + 5000 * 10000; __fire('PLAYER_MONEY')")
check(a.run("return #__confirms") == 1 and "Bob" in a.run("return __confirms[1].t"), "Dopis bez značky: dotaz")
confirm(a, 1)
check(debt(a) == "paid:0", "Započítat = zaplaceno", debt(a))

# --- po zavření schránky zase trade ------------------------------------------------------------
w = setup()
b = w.p("Bob")
b.run("__fire('MAIL_SHOW'); __fire('MAIL_CLOSED'); __mailtab = nil; L.Pay('Anna-Drakthul')")
check(b.run("return __mailtab") is None and b.run("return __traded") is not None, "Po zavření schránky zase trade")

print()
print("CHYBY pošta:", FAILS or "žádné")
