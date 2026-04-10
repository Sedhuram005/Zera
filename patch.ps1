$content = [IO.File]::ReadAllText('.\frontend.html')

$budgetHeroOld = 'Allocate ?1,20,000 / month'
$budgetHeroNew = '<div style="display:flex;align-items:center;gap:10px;">Monthly Income <input type="number" id="base-income" value="120000" oninput="renderBudget()" style="background:var(--s3);border:1px solid var(--g);color:var(--tx);font-size:16px;font-weight:bold;padding:4px 8px;border-radius:6px;width:120px;outline:none;"></div>'
$content = $content.Replace($budgetHeroOld, $budgetHeroNew)

$content = $content -replace 'oninput="updCB\(\)"', 'oninput="renderBudget()"'

$updcbOld = 'function updCB() {
  const n = +document.getElementById(''bn'').value, w = +document.getElementById(''bw'').value, s = +document.getElementById(''bs'').value;
  if (n + w + s !== 100) {
    document.getElementById(''bval'').innerHTML = ''<div style="color:var(--tx-m);font-size:12px">Total must equal 100%</div>'';
    return;
  }
  document.getElementById(''bval'').innerHTML = '''';
}'

$updcbNew = 'function renderBudget() {
  const inc = +document.getElementById("base-income").value || 0;
  const nAmt = inc * 0.5; const wAmt = inc * 0.3; const sAmt = inc * 0.2;
  const bdef = document.getElementById("bd-def");
  if (bdef) {
    bdef.innerHTML = 
      <div class="bg">
        <div class="card" style="margin:0"><div class="ct">Needs — 50%</div><div style="font-size:26px;font-weight:700;margin-bottom:14px;">?</div>
          <div class="bcb"><div class="bcn"><svg width="12" height="12" style="color:var(--g);vertical-align:middle;margin-right:6px"><use href="#ic-house"/></svg>Housing</div><div class="bct"><div class="bcf" style="width:30%;background:var(--g)"></div></div><div class="bca">?</div></div>
          <div class="bcb"><div class="bcn"><svg width="12" height="12" style="color:var(--g);vertical-align:middle;margin-right:6px"><use href="#ic-shopping"/></svg>Groceries</div><div class="bct"><div class="bcf" style="width:10%;background:var(--g2)"></div></div><div class="bca">?</div></div>
        </div>
        <div class="card" style="margin:0"><div class="ct">Wants — 30%</div><div style="font-size:26px;font-weight:700;margin-bottom:14px;">?</div>
          <div class="bcb"><div class="bcn"><svg width="12" height="12" style="color:var(--g);vertical-align:middle;margin-right:6px"><use href="#ic-dining"/></svg>Dining Out</div><div class="bct"><div class="bcf" style="width:23%;background:var(--g)"></div></div><div class="bca">?</div></div>
        </div>
      </div>
      <div class="bsc"><div class="sl">Savings — 20%</div><div class="sv" style="font-size:30px;margin:6px 0">? / month</div><div style="font-size:12px;color:var(--tx-m);margin-top:6px">? per year</div></div>
    ;
  }
  const n = +document.getElementById("bn").value || 0;
  const w = +document.getElementById("bw").value || 0;
  const s = +document.getElementById("bs").value || 0;
  if (n + w + s === 100) {
    document.getElementById("bval").innerHTML = 
      <div style="display:flex;gap:12px;margin-top:16px;">
        <div style="flex:1;background:rgba(0,255,0,0.05);padding:14px;border-radius:10px;border:1px solid rgba(0,255,0,0.2);">
          <div style="font-size:12px;color:var(--tx-m);margin-bottom:4px;">Needs Allocation</div><div style="font-size:20px;font-weight:700;color:var(--tx)">?</div>
        </div>
        <div style="flex:1;background:rgba(0,255,0,0.05);padding:14px;border-radius:10px;border:1px solid rgba(0,255,0,0.2);">
          <div style="font-size:12px;color:var(--tx-m);margin-bottom:4px;">Wants Allocation</div><div style="font-size:20px;font-weight:700;color:var(--tx)">?</div>
        </div>
        <div style="flex:1;background:rgba(0,255,0,0.08);padding:14px;border-radius:10px;border:1px solid rgba(0,255,0,0.4);box-shadow:0 4px 12px rgba(0,255,0,0.1);">
          <div style="font-size:12px;color:var(--g);margin-bottom:4px;font-weight:600;">Savings Allocation</div><div style="font-size:20px;font-weight:800;color:var(--g)">?</div>
        </div>
      </div>
    ;
  } else {
    document.getElementById("bval").innerHTML = ''<div style="color:#ff4444;font-size:13px;margin-top:14px;background:rgba(255,0,0,0.1);padding:8px 12px;border-radius:6px;border:1px solid rgba(255,0,0,0.2);">Error: Your allocation adds up to '' + (n+w+s) + ''%. It must equal exactly 100%.</div>'';
  }
}
window.addEventListener("DOMContentLoaded", () => setTimeout(()=>renderBudget(), 500));
'
$content = $content.Replace($updcbOld, $updcbNew)
[IO.File]::WriteAllText('.\frontend.html', $content)
echo "Done"
