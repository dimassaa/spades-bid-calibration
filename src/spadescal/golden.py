"""Golden hands for the browser bid advisor.

The page is a JavaScript port of the level-A playout. To make its self-check
meaningful, the Python side uses the *same* PRNG (mulberry32), the same
Fisher-Yates shuffle and the same deal order, then runs the vectorised level-A
engine. Twenty fixed hands are simulated for 2,000 playouts each and the exact
integer trick counts are embedded in the page; the self-check requires an
exact match of every count (and mu within 1e-4 as a cross-language guard).
"""

from __future__ import annotations

import json
import os

import numpy as np

from .cards import hand_masks
from .play import play_batch

SEED = 20261129
K_PAGE = 2000
N_GOLDEN = 20
# Dated manual equivalence evidence recorded by the manifest (SPEC 7.2).
EXPLORER_SELFCHECK = "20/20 (HeadlessChrome 158.0.0.0, 2026-11-30)"
_MASK32 = 0xFFFFFFFF


class Mulberry32:
    """The PRNG used by the page; exporters must not substitute numpy RNG."""

    def __init__(self, seed: int):
        self.state = seed & _MASK32

    def next_float(self) -> float:
        self.state = (self.state + 0x6D2B79F5) & _MASK32
        t = ((self.state ^ (self.state >> 15)) * (1 | self.state)) & _MASK32
        inner = ((t ^ (t >> 7)) * (61 | t)) & _MASK32
        t = (t ^ ((t + inner) & _MASK32)) & _MASK32
        return ((t ^ (t >> 14)) & _MASK32) / 4294967296.0


def shuffle(deck, rng: Mulberry32) -> None:
    for i in range(len(deck) - 1, 0, -1):
        j = int(rng.next_float() * (i + 1))
        deck[i], deck[j] = deck[j], deck[i]


def golden_hands() -> list[list[int]]:
    rng = Mulberry32(SEED)
    hands = []
    for _ in range(N_GOLDEN):
        deck = list(range(52))
        shuffle(deck, rng)
        hands.append(sorted(deck[:13]))
    return hands


def _masks(cards) -> np.ndarray:
    masks = np.zeros((4,), dtype=np.uint16)
    for cid in cards:
        masks[cid // 13] |= np.uint16(1 << (cid % 13))
    return masks


def simulate(hand, K: int = K_PAGE) -> np.ndarray:
    """Return the bidder's exact integer trick counts for ``K`` playouts."""
    rng = Mulberry32(SEED)
    own = set(int(c) for c in hand)
    rest = [c for c in range(52) if c not in own]
    hands = np.zeros((K, 4, 4), dtype=np.uint16)
    hands[:, 0] = _masks(hand)
    for k in range(K):
        deck = list(rest)
        shuffle(deck, rng)
        for seat in range(1, 4):
            hands[k, seat] = _masks(deck[(seat - 1) * 13 : seat * 13])
    tricks = play_batch(hands, np.zeros(K, dtype=np.int64), level="A")
    return tricks[:, 0]


def contract_ev(counts: np.ndarray, contract: int) -> float:
    if contract == 0:
        p0 = float((counts == 0).mean())
        return 100.0 * p0 - 100.0 * (1.0 - p0)
    points = np.where(counts >= contract, 9 * contract + counts, -10 * contract)
    return float(points.mean())


def golden_table() -> dict:
    entries = []
    for hand in golden_hands():
        counts = simulate(hand)
        ev = [contract_ev(counts, c) for c in range(14)]
        entries.append(
            {
                "hand": [int(c) for c in hand],
                "counts": [int(x) for x in counts],
                "mu": float(counts.mean()),
                "p0": float((counts == 0).mean()),
                "ev": ev,
                "recommended": int(np.argmax(ev)),
            }
        )
    return {"seed": SEED, "K": K_PAGE, "hands": entries}


def write_golden(summaries_dir: str, table: dict | None = None) -> str:
    table = golden_table() if table is None else table
    os.makedirs(summaries_dir, exist_ok=True)
    path = os.path.join(summaries_dir, "golden_hands.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(table, fh, separators=(",", ":"))
        fh.write("\n")
    return path


def write_explorer(summaries_dir: str, reports_dir: str) -> str:
    path = os.path.join(summaries_dir, "golden_hands.json")
    with open(path, encoding="utf-8") as fh:
        table = json.load(fh)
    os.makedirs(reports_dir, exist_ok=True)
    html = _explorer_html(table)
    out = os.path.join(reports_dir, "hand_explorer.html")
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(html)
    return out


def _explorer_html(table: dict) -> str:
    payload = json.dumps(table, separators=(",", ":"))
    return (
        EXPLORER_HEAD
        + "<script>\nconst GOLDEN = "
        + payload
        + ";\n"
        + EXPLORER_JS
        + "</script>\n</body></html>\n"
    )


EXPLORER_HEAD = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Spades bid advisor (level A)</title>
<style>
body{font-family:-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;max-width:900px;margin:1.5rem auto;padding:0 1rem;color:#1b1b1b}
h1{font-size:1.4rem;margin-bottom:.2rem}
.sub{color:#555;margin-top:0}
.grid{display:grid;grid-template-columns:repeat(13,1fr);gap:4px;margin:.4rem 0 1rem}
button.card{font:600 .75rem/1 inherit;padding:.35rem 0;border:1px solid #bbb;border-radius:4px;background:#fff;color:#111;cursor:pointer}
button.card[aria-pressed="true"]{background:#0072B2;color:#fff;border-color:#005a8e}
button.card:focus-visible, button.action:focus-visible{outline:3px solid #E69F00;outline-offset:1px}
.suit{font-weight:700;margin:.5rem 0 .1rem}
button.action{font:600 .9rem/1 inherit;padding:.55rem .9rem;border:1px solid #0072B2;border-radius:5px;background:#0072B2;color:#fff;cursor:pointer}
#status{min-height:1.2rem;color:#444}
table{border-collapse:collapse;font-size:.85rem;margin-top:.6rem}
th,td{border:1px solid #ddd;padding:.2rem .45rem;text-align:right}
th:first-child,td:first-child{text-align:left}
.bar{display:inline-block;height:.7rem;background:#009E73}
@media (prefers-reduced-motion: reduce){*{transition:none!important;animation:none!important}}
</style></head><body>
<h1>Spades bid advisor</h1>
<p class="sub">Pick your 13 cards, then simulate 2,000 level-A playouts with the same seeded
engine as the study. The advisor treats your own trick count as the partnership contract:
it is a solo bid guide, not a model of your partner.</p>
<p class="sub"><strong>Equivalence guard:</strong> the page embeds 20 golden hands from the Python
engine; <button class="action" id="selfcheckbtn" type="button">run self-check</button>
<span id="selfcheck" aria-live="polite">not run</span></p>
<div id="hand" class="grid" role="group" aria-label="card grid"></div>
<p id="selected" aria-live="polite">0 of 13 cards selected</p>
<button class="action" id="run" type="button">Simulate</button>
<p id="status" aria-live="polite"></p>
<div id="result" aria-live="polite"></div>
"""


EXPLORER_JS = r"""
const SUITS = ["C","D","H","S"];
const RANKS = "23456789TJQKA";
const NAME = c => SUITS[Math.floor(c/13)] + RANKS[c%13];
function mulberry32(seed){let a=seed|0;return function(){a=(a+0x6D2B79F5)|0;let t=Math.imul(a^(a>>>15),1|a);t=(t+Math.imul(t^(t>>>7),61|t))^t;return ((t^(t>>>14))>>>0)/4294967296;};}
function shuffle(arr,rng){for(let i=arr.length-1;i>0;i--){const j=Math.floor(rng()*(i+1));const t=arr[i];arr[i]=arr[j];arr[j]=t;}}
function parity(seat){return seat%2;}
function currentWinner(trick){let w=trick[0];for(let k=1;k<trick.length;k++){const c=trick[k];if((c[1]===w[1]&&c[2]>w[2])||(c[1]===3&&w[1]!==3))w=c;}return w;}
function hasSuit(hand,suit){return hand.some(c=>Math.floor(c/13)===suit);}
function lowestOfSuit(hand,suit){let best=null,bestRank=99;for(const c of hand){const s=Math.floor(c/13),r=c%13;if(s===suit&&r<bestRank){bestRank=r;best=c;}}return best;}
function cheapest(hand){let best=hand[0],bk=(hand[0]%13)*4+Math.floor(hand[0]/13);for(const c of hand){const k=(c%13)*4+Math.floor(c/13);if(k<bk){bk=k;best=c;}}return best;}
function chooseA(hand,trick){
  if(trick.length===0){
    const side=[0,1,2].filter(s=>hasSuit(hand,s));
    if(side.length===0)return lowestOfSuit(hand,3);
    let bestSuit=side[0],bestLen=-1;
    for(const s of side){const len=hand.filter(c=>Math.floor(c/13)===s).length;if(len>bestLen){bestLen=len;bestSuit=s;}}
    return lowestOfSuit(hand,bestSuit);
  }
  const led=trick[0][1], w=currentWinner(trick), opp=parity(w[0])!==parity((trick[0][0]+trick.length)%4);
  if(hasSuit(hand,led)){
    let win=null,winRank=99;
    if(opp){for(const c of hand){const s=Math.floor(c/13),r=c%13;const beats=(s===w[1]&&r>w[2])||(s===3&&w[1]!==3);if(s===led&&beats&&r<winRank){winRank=r;win=c;}}}
    if(win!==null)return win;
    return lowestOfSuit(hand,led);
  }
  if(opp){
    let win=null,winRank=99;
    for(const c of hand){const s=Math.floor(c/13),r=c%13;const beats=(w[1]!==3)||(r>w[2]);if(s===3&&beats&&r<winRank){winRank=r;win=c;}}
    if(win!==null)return win;
  }
  return cheapest(hand);
}
function playout(handIds,rng){
  const own=new Set(handIds), deck=[];
  for(let c=0;c<52;c++)if(!own.has(c))deck.push(c);
  shuffle(deck,rng);
  const hands=[handIds.slice(),deck.slice(0,13),deck.slice(13,26),deck.slice(26,39)];
  let leader=0;const tricks=[0,0,0,0];
  for(let t=0;t<13;t++){
    const trick=[];
    for(let j=0;j<4;j++){
      const actor=(leader+j)%4;
      const card=chooseA(hands[actor],trick);
      const idx=hands[actor].indexOf(card);
      hands[actor].splice(idx,1);
      trick.push([actor,Math.floor(card/13),card%13]);
    }
    const w=currentWinner(trick);
    tricks[w[0]]++;leader=w[0];
  }
  return tricks[0];
}
function contractEv(counts,c){
  if(c===0){const p0=counts.filter(x=>x===0).length/counts.length;return 100*p0-100*(1-p0);}
  let total=0;for(const t of counts){total+=(t>=c?9*c+t:-10*c);}return total/counts.length;
}
function simulate(handIds,K){
  const rng=mulberry32(GOLDEN.seed);const counts=[];
  for(let k=0;k<K;k++)counts.push(playout(handIds,rng));
  return counts;
}
const handEl=document.getElementById('hand');
const selected=new Set();
for(let suit=3;suit>=0;suit--){
  const row=document.createElement('div');
  row.className='suit';row.textContent=SUITS[suit];
  handEl.appendChild(row);
  for(let r=12;r>=0;r--){
    const id=suit*13+r;
    const b=document.createElement('button');
    b.type='button';b.className='card';b.textContent=NAME(id);b.setAttribute('aria-pressed','false');
    b.addEventListener('click',()=>{
      if(selected.has(id)){selected.delete(id);b.setAttribute('aria-pressed','false');}
      else if(selected.size<13){selected.add(id);b.setAttribute('aria-pressed','true');}
      document.getElementById('selected').textContent=selected.size+' of 13 cards selected';
    });
    handEl.appendChild(b);
  }
}
document.getElementById('run').addEventListener('click',()=>{
  const status=document.getElementById('status');
  if(selected.size!==13){status.textContent='Select exactly 13 cards.';return;}
  status.textContent='Running 2,000 level-A playouts...';
  const handIds=[...selected];
  setTimeout(()=>{
    const counts=simulate(handIds,GOLDEN.K);
    const hist=new Array(14).fill(0);for(const t of counts)hist[t]++;
    const mu=counts.reduce((a,b)=>a+b,0)/counts.length;
    const p0=hist[0]/counts.length;
    const evs=[];for(let c=0;c<14;c++)evs.push(contractEv(counts,c));
    let best=0;for(let c=1;c<14;c++)if(evs[c]>evs[best])best=c;
    let rows='';
    for(let c=0;c<14;c++){
      rows+='<tr><td>'+(c===0?'0 (nil)':c)+'</td><td>'+evs[c].toFixed(2)+'</td><td>'+(c===best?'best':'')+'</td></tr>';
    }
    let bars='';
    for(let t=0;t<14;t++){if(!hist[t])continue;bars+='<div>'+t+' tricks: <span class="bar" style="width:'+Math.min(100,hist[t]/counts.length*600)+'px"></span> '+hist[t]+'</div>';}
    document.getElementById('result').innerHTML=
      '<p><strong>&mu; = '+mu.toFixed(3)+' tricks, p&#8320; = '+p0.toFixed(3)+'</strong>; recommended '+(best===0?'nil':('contract '+best))+' (EV '+evs[best].toFixed(2)+' points).</p>'+
      '<div>'+bars+'</div><table><thead><tr><th>contract</th><th>EV (points)</th><th></th></tr></thead><tbody>'+rows+'</tbody></table>';
    status.textContent='Done.';
  },0);
});
document.getElementById('selfcheckbtn').addEventListener('click',()=>{
  const out=document.getElementById('selfcheck');
  out.textContent='running...';
  setTimeout(()=>{
    let ok=0;
    for(const h of GOLDEN.hands){
      const counts=simulate(h.hand,GOLDEN.K);
      let same=counts.length===h.counts.length;
      if(same){for(let i=0;i<counts.length;i++){if(counts[i]!==h.counts[i]){same=false;break;}}}
      const mu=counts.reduce((a,b)=>a+b,0)/counts.length;
      if(same&&Math.abs(mu-h.mu)<=1e-4)ok++;
    }
    out.textContent=ok+'/'+GOLDEN.hands.length;
  },0);
});
"""
