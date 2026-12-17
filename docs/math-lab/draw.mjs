// 生成物：packages/ui/src/draw から scripts/bundle-formula.mjs で作る。手で直さない（npm run lab:bundle）
Object.fromEntries(Object.entries({
	α: "\\alpha",
	β: "\\beta",
	γ: "\\gamma",
	δ: "\\delta",
	ε: "\\varepsilon",
	θ: "\\theta",
	λ: "\\lambda",
	μ: "\\mu",
	ν: "\\nu",
	π: "\\pi",
	ρ: "\\rho",
	σ: "\\sigma",
	τ: "\\tau",
	φ: "\\varphi",
	χ: "\\chi",
	ω: "\\omega",
	Σ: "\\Sigma",
	Φ: "\\Phi",
	Ω: "\\Omega",
	"∩": "\\cap ",
	"∪": "\\cup ",
	"−": "-"
}).filter(([k]) => /\p{L}/u.test(k)).map(([k, v]) => [v.slice(1).replace("var", ""), v]));
// packages/engine/src/lab.ts
const isCount = (x) => Number.isInteger(x) && x >= 0;
const lnFact = (() => {
	const t = [0];
	return (k) => {
		for (let i = t.length; i <= k; i++) t[i] = t[i - 1] + Math.log(i);
		return t[k];
	};
})();
const lnComb = (n, k) => k < 0 || k > n ? -Infinity : lnFact(n) - lnFact(k) - lnFact(n - k);
const key = (v) => Number(v.toPrecision(15));
/** 値の表を n 回引いて足した値の分布（たたみこみ）：とる値（小さい順）と確率 */
function tableSum(m) {
	const tot = m.weights.reduce((a, b) => a + b, 0);
	let dist = /* @__PURE__ */ new Map([[0, 1]]);
	for (let i = 0; i < m.n; i++) {
		const next = /* @__PURE__ */ new Map();
		for (const [s, q] of dist) m.values.forEach((v, j) => {
			const w = m.weights[j] / tot;
			if (w > 0) next.set(key(s + v), (next.get(key(s + v)) ?? 0) + q * w);
		});
		dist = next;
	}
	const support = [...dist.keys()].sort((a, b) => a - b);
	return {
		support,
		probs: support.map((x) => dist.get(x))
	};
}
/** 理論のモデルの確率（supportOf の並び。0/1 の起き方は k＝0〜n。合計1） */
function modelPmf(m) {
	if (m.kind === "table") return tableSum(m).probs;
	const out = [];
	for (let k = 0; k <= m.n; k++) if (m.kind === "binom") {
		if (m.p === 0 || m.p === 1) {
			out.push(k === (m.p === 1 ? m.n : 0) ? 1 : 0);
			continue;
		}
		out.push(Math.exp(lnComb(m.n, k) + k * Math.log(m.p) + (m.n - k) * Math.log(1 - m.p)));
	} else out.push(Math.exp(lnComb(m.success, k) + lnComb(m.total - m.success, m.n - k) - lnComb(m.total, m.n)));
	return out;
}
/** ポアソン分布 Po(λ) の確率（k＝0〜kmax）。つながりの図で二項分布と並べる（stats2-course #188 04）。
*  上限のない分布なので kmax で切る（合計は1より少し小さい）。λ は0以上 */
function poissonPmf(lambda, kmax) {
	if (!(lambda >= 0) || !Number.isFinite(lambda)) throw new Error(`λ は0以上の有限の数：${lambda}`);
	if (!isCount(kmax)) throw new Error(`kmax は0以上の整数：${kmax}`);
	if (lambda === 0) return Array.from({ length: kmax + 1 }, (_, k) => k === 0 ? 1 : 0);
	return Array.from({ length: kmax + 1 }, (_, k) => Math.exp(-lambda + k * Math.log(lambda) - lnFact(k)));
}
/** r 回目の成功が k 回目の試行で起きる確率（k＝0〜kmax。k＜r は0）。r＝1 で幾何分布、2以上で負の二項分布。
*  P(k)＝C(k−1, r−1) p^r (1−p)^(k−r)。平均 r/p・分散 r(1−p)/p²（stats2-course #188 04b） */
function negbinomPmf(r, p, kmax) {
	if (!isCount(r) || r < 1) throw new Error(`r は1以上の整数：${r}`);
	if (!(p > 0 && p <= 1)) throw new Error(`p は0より大きく1以下：${p}`);
	if (!isCount(kmax)) throw new Error(`kmax は0以上の整数：${kmax}`);
	return Array.from({ length: kmax + 1 }, (_, k) => {
		if (k < r) return 0;
		if (p === 1) return k === r ? 1 : 0;
		return Math.exp(lnComb(k - 1, r - 1) + r * Math.log(p) + (k - r) * Math.log(1 - p));
	});
}
/** 正規分布 N(μ, σ²) の密度。二項分布の棒に重ねる曲線に使う（棒の幅1なので、密度の値が棒の高さに並ぶ）。σ は0より大きい */
function normalDensity(x, mean, sd) {
	if (!(sd > 0)) throw new Error(`σ は0より大きい：${sd}`);
	const z = (x - mean) / sd;
	return Math.exp(-z * z / 2) / (sd * Math.sqrt(2 * Math.PI));
}
// packages/engine/src/describe.ts
const need = (xs, n, what) => {
	if (xs.length < n) throw new RangeError(`${what}は ${n} 個以上のデータで決まる`);
	if (xs.some((x) => !Number.isFinite(x))) throw new RangeError("データは有限の数");
};
const sorted = (xs) => [...xs].sort((a, b) => a - b);
/** 並べたデータの中央値（並べてあることを前提にする） */
const midOfSorted = (s) => {
	const n = s.length;
	return n % 2 ? s[(n - 1) / 2] : (s[n / 2 - 1] + s[n / 2]) / 2;
};
/** 平均 x̄＝Σx÷n */
function dataMean(xs) {
	need(xs, 1, "平均");
	return xs.reduce((a, x) => a + x, 0) / xs.length;
}
/** 中央値：n が奇数なら (n＋1)/2 番目、偶数なら n/2 番目と n/2＋1 番目の平均 */
function dataMedian(xs) {
	need(xs, 1, "中央値");
	return midOfSorted(sorted(xs));
}
/** 四分位数（教材の決め方：半分ずつの中央値）。n≧2 */
function dataQuartiles(xs) {
	need(xs, 2, "四分位数");
	const s = sorted(xs), n = s.length, h = Math.floor(n / 2);
	return {
		q1: midOfSorted(s.slice(0, h)),
		q2: midOfSorted(s),
		q3: midOfSorted(s.slice(n - h))
	};
}
function fiveNum(xs) {
	const { q1, q2, q3 } = dataQuartiles(xs);
	const s = sorted(xs);
	const iqr = q3 - q1, lo = q1 - 1.5 * iqr, hi = q3 + 1.5 * iqr;
	const inside = s.filter((x) => x >= lo && x <= hi);
	return {
		min: s[0],
		max: s[s.length - 1],
		q1,
		q2,
		q3,
		iqr,
		lo,
		hi,
		wlo: inside[0],
		whi: inside[inside.length - 1],
		out: s.filter((x) => x < lo || x > hi),
		mean: dataMean(xs)
	};
}
// packages/engine/src/dists.ts
/** ln Γ(x)（x＞0。Lanczos の近似） */
function lnGamma(x) {
	const c = [
		76.18009172947146,
		-86.50532032941678,
		24.01409824083091,
		-1.231739572450155,
		.001208650973866179,
		-5395239384953e-18
	];
	let y = x, t = x + 5.5;
	t -= (x + .5) * Math.log(t);
	let s = 1.000000000190015;
	for (const ci of c) s += ci / ++y;
	return -t + Math.log(2.5066282746310007 * s / x);
}
/** t 分布 t(df) の密度・分布関数・左側累積 p の点 */
const tDensity = (t, df) => Math.exp(lnGamma((df + 1) / 2) - lnGamma(df / 2) - .5 * Math.log(df * Math.PI) - (df + 1) / 2 * Math.log(1 + t * t / df));
/** カイ二乗分布 χ²(df) */
const chi2Density = (x, df) => x <= 0 ? 0 : Math.exp((df / 2 - 1) * Math.log(x) - x / 2 - df / 2 * Math.log(2) - lnGamma(df / 2));
/** F 分布 F(d1, d2) */
const fDensity = (x, d1, d2) => x <= 0 ? 0 : Math.exp(.5 * (d1 * Math.log(d1 * x) + d2 * Math.log(d2) - (d1 + d2) * Math.log(d1 * x + d2)) - Math.log(x) - (lnGamma(d1 / 2) + lnGamma(d2 / 2) - lnGamma((d1 + d2) / 2)));
// packages/ui/src/draw/svg.ts
const COLORS = Object.fromEntries(Object.entries({
	"$type": "color",
	"bg": {
		"$value": "#f6f7f7",
		"$extensions": { "dark": "#0f1111" },
		"$description": "地"
	},
	"surface": {
		"$value": "#ffffff",
		"$extensions": { "dark": "#161919" },
		"$description": "カード"
	},
	"surface-2": {
		"$value": "#eef1f0",
		"$extensions": { "dark": "#1c2020" },
		"$description": "くぼみ（切り替えの台など）"
	},
	"raised": {
		"$value": "#ffffff",
		"$extensions": { "dark": "#222727" },
		"$description": "浮いた面（下から開く面・選んだ切り替え）"
	},
	"ink": {
		"$value": "#161a1a",
		"$extensions": { "dark": "#e6e9e8" },
		"$description": "文字（主）"
	},
	"ink-2": {
		"$value": "#48504f",
		"$extensions": { "dark": "#a6adab" },
		"$description": "文字（従）"
	},
	"ink-3": {
		"$value": "#626a69",
		"$extensions": { "dark": "#949c9a" },
		"$description": "文字（補足）"
	},
	"line": {
		"$value": "#e0e4e3",
		"$extensions": { "dark": "#252a2a" },
		"$description": "区切りの線"
	},
	"line-strong": {
		"$value": "#cbd1d0",
		"$extensions": { "dark": "#333a39" },
		"$description": "枠"
	},
	"accent": {
		"$value": "#0f7f73",
		"$extensions": { "dark": "#4fbfae" },
		"$description": "強い色（選んだもの・主ボタンだけ）"
	},
	"accent-ink": {
		"$value": "#ffffff",
		"$extensions": { "dark": "#06201c" },
		"$description": "強い色の上の文字"
	},
	"accent-soft": {
		"$value": "rgba(15, 127, 115, .08)",
		"$extensions": { "dark": "rgba(79, 191, 174, .12)" },
		"$description": "強い色の淡い地"
	},
	"scrim": {
		"$value": "rgba(0, 0, 0, .28)",
		"$extensions": { "dark": "rgba(0, 0, 0, .55)" },
		"$description": "シートを全体に広げたときの後ろの暗さ"
	},
	"flash": {
		"$value": "rgba(15, 127, 115, .16)",
		"$extensions": { "dark": "rgba(79, 191, 174, .20)" },
		"$description": "変わった所を一度だけ光らせる色"
	},
	"good": {
		"$value": "#2f7d3f",
		"$extensions": { "dark": "#7bc98a" },
		"$description": "予想が合った"
	},
	"bad": {
		"$value": "#c53b3b",
		"$extensions": { "dark": "#e66767" },
		"$description": "予想が外れた・成り立たない"
	},
	"accent-line": {
		"$value": "rgba(15, 127, 115, .35)",
		"$extensions": { "dark": "rgba(79, 191, 174, .40)" },
		"$description": "強い色の淡い枠（課題カード・解説の枠）"
	},
	"focus": {
		"$value": "#0f7f73",
		"$extensions": { "dark": "#4fbfae" },
		"$description": "解説で今見る所を囲む（強い色と同じ系統。注目する値の琥珀 data-hi と分ける）"
	},
	"mark": {
		"$value": "rgba(255, 196, 0, .45)",
		"$extensions": { "dark": "rgba(255, 196, 0, .35)" },
		"$description": "文の強調（蛍光ペン）"
	},
	"data-1": {
		"$value": "#2a78d6",
		"$extensions": { "dark": "#3987e5" },
		"$description": "データ：主の系列（棒・点・線）。ラボと静止図で同じ"
	},
	"data-hi": {
		"$value": "#b86e00",
		"$extensions": { "dark": "#c98500" },
		"$description": "データ：注目する値・求める確率"
	},
	"data-2": {
		"$value": "#6250d6",
		"$extensions": { "dark": "#9085e9" },
		"$description": "データ：2つ目の系列（比べる分布）"
	},
	"data-3": {
		"$value": "#c2416f",
		"$extensions": { "dark": "#d55181" },
		"$description": "データ：3つ目の系列"
	},
	"data-1-soft": {
		"$value": "#9dbfe8",
		"$extensions": { "dark": "#2b4566" },
		"$description": "データ：主の系列の注目しない棒"
	},
	"data-bg": {
		"$value": "#eaf1fb",
		"$extensions": { "dark": "#172231" },
		"$description": "データ：範囲の地（区間・面積）"
	},
	"data-hi-bg": {
		"$value": "#fbf1e3",
		"$extensions": { "dark": "#2e2412" },
		"$description": "データ：注目する範囲の地"
	},
	"figure-bg": {
		"$value": "#ffffff",
		"$extensions": { "dark": "#161919" },
		"$description": "図の地（静止図は端末がダークのとき暗い色に替わるので、地も面の色に合わせる。stats2-course #582）"
	},
	"band-1": {
		"$value": "#7d8f1c",
		"$extensions": { "dark": "#8a9d24" },
		"$description": "柱の色（上から1つ目。統計検定2級では「データを記述する」）。ライブラリ・島の地図。データの図の色と分ける。3色は色覚の違いでも見分けられる（全部の組で OKLab の差 ≥ 8）"
	},
	"band-2": {
		"$value": "#5556b2",
		"$extensions": { "dark": "#8384e0" },
		"$description": "柱の色（2つ目。「確率で考える」）"
	},
	"band-3": {
		"$value": "#923f1c",
		"$extensions": { "dark": "#bd5530" },
		"$description": "柱の色（3つ目。「推測する」）"
	},
	"k-pre": {
		"$value": "#6d7574",
		"$extensions": { "dark": "#7a8280" },
		"$description": "関係：前提"
	},
	"k-der": {
		"$value": "#2a78d6",
		"$extensions": { "dark": "#3987e5" },
		"$description": "関係：導出"
	},
	"k-gen": {
		"$value": "#2a78d6",
		"$extensions": { "dark": "#3987e5" },
		"$description": "関係：一般化・特殊化"
	},
	"k-conv": {
		"$value": "#b86e00",
		"$extensions": { "dark": "#c98500" },
		"$description": "関係：変換"
	},
	"k-con": {
		"$value": "#c2416f",
		"$extensions": { "dark": "#d55181" },
		"$description": "関係：対比"
	},
	"k-int": {
		"$value": "#2a78d6",
		"$extensions": { "dark": "#3987e5" },
		"$description": "関係：統合"
	},
	"k-app": {
		"$value": "#8b9392",
		"$extensions": { "dark": "#a6adab" },
		"$description": "関係：応用"
	}
}).filter(([k, v]) => !k.startsWith("$") && typeof v === "object").map(([k, v]) => [k, v.$value]));
const hexOf = (name) => {
	const v = COLORS[name];
	if (!v) throw new Error(`色 ${name} が tokens.json にない`);
	return v;
};
/** 小数1桁で書き、.0 を落とす（svgkit の f と同じ） */
const f1 = (v) => {
	const s = v.toFixed(1);
	return s.endsWith(".0") ? s.slice(0, -2) : s;
};
/** 小数3桁までで書き、末尾の0と点を落とす（figures.py の _num と同じ） */
/** 図の中の数。負の印は本文と同じ「−」（U+2212。教材の figures.py の _num と同じ。stats2-course の issue 868 の R9C-10：
*  箱ひげ図の「柵 -1」が本文の「−1」と違う字だった） */
const num = (v) => {
	const t = v.toFixed(3).replace(/0+$/, "").replace(/\.$/, "");
	return t === "-0" || t === "" ? "0" : t.replace("-", "−");
};
const esc = (t) => t.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
const NO_HEAD = "、。，．）」』】〕・ー々…）)";
const NO_TAIL = "（「『【〔(";
const charW = (ch) => ch.codePointAt(0) < 8192 ? .55 : 1;
/** 折り返し（全角1字＝1em、半角＝0.55em で幅を見積もる。半角の英数字の並びは途中で折らない。行頭・行末の禁則） */
function wrap(text, width, size) {
	const lines = [];
	let cur = "", cw = 0;
	for (const tok of text.match(/[0-9A-Za-z.,%₀-₉]+|\n|./gsu) ?? []) {
		if (tok === "\n") {
			lines.push(cur);
			cur = "";
			cw = 0;
			continue;
		}
		const tw = [...tok].reduce((s, ch) => s + charW(ch), 0) * size;
		if (cw + tw > width && cur) {
			const cs = [...cur];
			let at = -1;
			for (let k = cs.length - 1; k > 0 && k >= cs.length - 8; k--) if ("、・）」".includes(cs[k - 1]) || "（「".includes(cs[k])) {
				at = k;
				break;
			}
			const rest = at > 0 ? cs.slice(at).join("") : "";
			lines.push(at > 0 ? cs.slice(0, at).join("") : cur);
			cur = rest;
			cw = [...rest].reduce((s, ch) => s + charW(ch), 0) * size;
		}
		cur += tok;
		cw += tw;
	}
	if (cur) lines.push(cur);
	for (let i = 1; i < lines.length; i++) {
		while (lines[i] && NO_HEAD.includes(lines[i][0]) && lines[i - 1] && lines[i - 1].length > 1) {
			const run = /[0-9A-Za-z.,%₀-₉]+$/u.exec(lines[i - 1])?.[0];
			const k = run && run.length < lines[i - 1].length ? run.length : 1;
			lines[i] = lines[i - 1].slice(-k) + lines[i];
			lines[i - 1] = lines[i - 1].slice(0, -k);
		}
		while (lines[i - 1] && NO_TAIL.includes(lines[i - 1].slice(-1))) {
			lines[i] = lines[i - 1].slice(-1) + lines[i];
			lines[i - 1] = lines[i - 1].slice(0, -1);
		}
	}
	const out = lines.filter((l) => l);
	return out.length ? out : [""];
}
/** 高さをあとで決める描き場（figures.py の Canvas と同じ：幅 360・角の丸い地） */
var Canvas = class {
	theme;
	w = 360;
	parts = [];
	constructor(theme) {
		this.theme = theme;
	}
	/** 字の大きさ：page は図が画面の幅（約 330px）に縮むので、実寸で 11px を下回らないよう 1.1 倍にする（画面の原則 6） */
	fs(size) {
		return this.theme === "page" ? Math.round(size * 1.1 * 10) / 10 : size;
	}
	/** 文字のふち（棒に重なる数を読めるようにする）：file は図の地、page は画面の面の色 */
	get halo() {
		return this.theme === "file" ? "figure-bg" : "surface";
	}
	/** 色の付け方：file は値、page は CSS の変数（値は予備） */
	paint(props) {
		if (this.theme === "file") return Object.entries(props).map(([p, n]) => ` ${p}="${hexOf(n)}"`).join("");
		return ` style="${Object.entries(props).map(([p, n]) => `${p}:var(--${n}, ${hexOf(n)})`).join(";")}"`;
	}
	add(s) {
		this.parts.push(s);
	}
	text(x, y, t, size = 12, color = "ink", anchor = "start", weight) {
		const wt = weight ? ` font-weight="${weight}"` : "";
		this.add(`<text x="${f1(x)}" y="${f1(y)}" font-size="${this.fs(size)}"${this.paint({ fill: color })} text-anchor="${anchor}"${wt}>${esc(t)}</text>`);
	}
	line(x1, y1, x2, y2, color = "ink-2", width = 1, dash) {
		const d = dash ? ` stroke-dasharray="${dash}"` : "";
		this.add(`<line x1="${f1(x1)}" y1="${f1(y1)}" x2="${f1(x2)}" y2="${f1(y2)}"${this.paint({ stroke: color })} stroke-width="${width}"${d}/>`);
	}
	rect(x, y, w, h, fill, rx = 0, opacity) {
		const op = opacity !== void 0 ? ` fill-opacity="${opacity}"` : "";
		this.add(`<rect x="${f1(x)}" y="${f1(y)}" width="${f1(w)}" height="${f1(h)}" rx="${rx}"${this.paint({ fill })}${op}/>`);
	}
	/** 丸：fill を null にすると塗らない（枠だけ） */
	circle(cx, cy, r, fill, stroke, width = 1.5) {
		const props = {};
		if (fill) props.fill = fill;
		if (stroke) props.stroke = stroke;
		const nofill = fill ? "" : " fill=\"none\"";
		const sw = stroke ? ` stroke-width="${width}"` : "";
		this.add(`<circle cx="${f1(cx)}" cy="${f1(cy)}" r="${f1(r)}"${nofill}${this.paint(props)}${sw}/>`);
	}
	para(x, y, text, width, size = 13, color = "ink", weight, lh = 1.45) {
		const ls = wrap(text, width, this.fs(size));
		const step = this.fs(size) * lh;
		ls.forEach((l, i) => this.text(x, y + i * step, l, size, color, "start", weight));
		return y + ls.length * step;
	}
	/** 仕上げ：高さを決め、地を一番下に敷く。page では幅を画面に合わせる */
	done(h, label) {
		const H = Math.trunc(h);
		const bg = this.theme === "file" ? `<rect width="${this.w}" height="${H}" rx="10"${this.paint({ fill: "figure-bg" })}/>` : "";
		const size = this.theme === "file" ? ` width="${this.w}" height="${H}"` : "";
		return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${this.w} ${H}"${size} font-family="sans-serif" role="img" aria-label="${esc(label)}">` + bg + this.parts.join("") + "</svg>";
	}
};
// packages/ui/src/draw/curve.ts
const CURVE_FAMILIES = [
	"normal",
	"uniform",
	"expo",
	"t",
	"chi2",
	"f"
];
/** 密度の関数と平均（平均がない分布は NaN） */
function densityOf(sp) {
	switch (sp.family) {
		case "normal": return {
			f: (x) => normalDensity(x, sp.mu, sp.sigma),
			mean: sp.mu,
			name: `正規分布 N(${num(sp.mu)}, ${num(sp.sigma)}²)`,
			short: `N(${num(sp.mu)}, ${num(sp.sigma)}²)`
		};
		case "uniform": return {
			f: (x) => x >= sp.a && x <= sp.b ? 1 / (sp.b - sp.a) : 0,
			mean: (sp.a + sp.b) / 2,
			name: `一様分布（${num(sp.a)}〜${num(sp.b)}）`,
			short: `一様 ${num(sp.a)}〜${num(sp.b)}`
		};
		case "expo": return {
			f: (x) => x >= 0 ? sp.lam * Math.exp(-sp.lam * x) : 0,
			mean: 1 / sp.lam,
			name: `指数分布（λ＝${num(sp.lam)}）`,
			short: `指数 λ＝${num(sp.lam)}`
		};
		case "t": return {
			f: (x) => tDensity(x, sp.df),
			mean: sp.df > 1 ? 0 : NaN,
			name: `t 分布 t(${sp.df})`,
			short: `t(${sp.df})`
		};
		case "chi2": {
			const g = (x) => chi2Density(x === 0 ? 1e-12 : x, sp.df);
			const cap = sp.df < 2 ? 2.5 * g(.5) : Infinity;
			return {
				f: (x) => Math.min(g(x), cap),
				mean: sp.df,
				name: `カイ二乗分布 χ²(${sp.df})`,
				short: `χ²(${sp.df})`
			};
		}
		case "f": {
			const g = (x) => fDensity(x === 0 ? 1e-12 : x, sp.d1, sp.d2);
			const cap = sp.d1 <= 2 ? 2.5 * g(.5) : Infinity;
			return {
				f: (x) => Math.min(g(x), cap),
				mean: sp.d2 > 2 ? sp.d2 / (sp.d2 - 2) : NaN,
				name: `F 分布 F(${sp.d1}, ${sp.d2})`,
				short: `F(${sp.d1}, ${sp.d2})`
			};
		}
	}
}
function drawCurve(sp, theme = "file") {
	const c = new Canvas(theme);
	const unit = sp.unit ?? "";
	let y = 8;
	if (sp.title) y = c.para(8, 22, sp.title, 344, 13.5, "ink", "bold") - 8;
	const top = y + 26, base = y + 190, left = 20, right = 340;
	const { f, mean, name, short } = densityOf(sp);
	const [lo, hi, step] = sp.ticks;
	const X = (v) => left + (v - lo) / (hi - lo) * 320;
	const xs = Array.from({ length: 241 }, (_, i) => lo + (hi - lo) * i / 240);
	const g = sp.overlay ? (x) => normalDensity(x, sp.overlay.mu, sp.overlay.sigma) : null;
	const pmax = Math.max(...xs.map(f).filter(Number.isFinite), ...g ? xs.map(g) : []);
	const scale = (base - top - 18) / pmax;
	const Y = (v) => base - (Number.isFinite(v) ? v : pmax) * scale;
	c.line(left, base, right, base, "ink-2", 1);
	for (const sh of sp.shade ?? []) {
		const outside = "outside" in sh;
		const parts = outside ? [[lo, sh.outside[0]], [sh.outside[1], hi]] : [[sh.from, sh.to]];
		for (const [a0, b0] of parts) {
			const a = Math.max(a0, lo), b = Math.min(b0, hi);
			if (b <= a) continue;
			const pts = Array.from({ length: 81 }, (_, i) => a + (b - a) * i / 80);
			const d = `M${f1(X(a))},${base} ` + pts.map((x) => `L${f1(X(x))},${f1(Y(f(x)))}`).join(" ") + ` L${f1(X(b))},${base} Z`;
			c.add(`<path d="${d}"${c.paint({ fill: outside ? "data-hi" : "data-1" })} fill-opacity="${outside ? .55 : .35}"/>`);
		}
		if (sh.label) {
			if (outside) c.text(right, base - 62, sh.label, 11.5, "data-hi", "end", "bold");
			else {
				const mid = (sh.from + sh.to) / 2;
				c.add(`<text x="${f1(X(mid))}" y="${f1(base - f(mid) * scale * .45)}" font-size="${c.fs(12.5)}"${c.paint({
					fill: "ink",
					stroke: c.halo
				})} text-anchor="middle" font-weight="bold" stroke-width="4" paint-order="stroke">${esc(sh.label)}</text>`);
			}
		}
	}
	c.add(`<path d="M${xs.map((x) => `${f1(X(x))},${f1(Y(f(x)))}`).join(" L")}" fill="none"${c.paint({ stroke: "data-1" })} stroke-width="2.2"/>`);
	(sp.marks ?? []).forEach((mk, i) => {
		c.line(X(mk.x), top - 4 + i * 16, X(mk.x), base, "ink-2", 1.2, "4 3");
		c.text(X(mk.x) + 4, top + 6 + i * 16, mk.label, 11.5, "ink-2");
	});
	if (g) c.add(`<path d="M${xs.map((x) => `${f1(X(x))},${f1(Y(g(x)))}`).join(" L")}" fill="none"${c.paint({ stroke: "ink" })} stroke-width="1.6" stroke-dasharray="4 3"/>`);
	for (let t = lo; t <= hi + 1e-9; t += step) c.text(X(t), base + 15, num(t), 11, "ink-2", "middle");
	if ((sp.mark_mean ?? true) && Number.isFinite(mean)) {
		const mx = X(mean);
		c.add(`<path d="M${f1(mx)},${base + 20} l-7,12 h14 z"${c.paint({ fill: "data-hi" })}/>`);
		c.text(mx, base + 46, `平均 ${num(Number(mean.toFixed(2)))}${unit}`, 12, "data-hi", "middle", "bold");
	}
	y = base + 58;
	if (sp.overlay || sp.label) {
		c.line(8, y + 8, 20, y + 8, "data-1", 2.2);
		const lab = sp.label ?? short;
		c.text(24, y + 12, lab, 12, "ink-2");
		if (sp.overlay) {
			let ox = 190;
			if (lab.length > 14) {
				y += 20;
				ox = 8;
			}
			c.line(ox, y + 8, ox + 12, y + 8, "ink", 1.6, "4 3");
			c.text(ox + 16, y + 12, sp.overlay.label ?? "重ねる分布", 12, "ink-2");
		}
		y += 20;
		for (const line of sp.lines ?? []) {
			c.text(8, y + 12, line, 12.5, "ink");
			y += 20;
		}
	}
	if (sp.note) y = c.para(8, y + 10, sp.note, 344, 12.5, "ink-2");
	return c.done(y + 6, `${name} の曲線${Number.isFinite(mean) ? `。平均は ${num(Number(mean.toFixed(2)))}${unit}` : ""}`);
}
// packages/ui/src/draw/dist.ts
const FAMILIES = [
	"binom",
	"bernoulli",
	"poisson",
	"geom",
	"hyper"
];
/** この関数で描ける設定か（離散：重ねる分布・帯・境目のないもの。連続：帯がなく、重ねるのは正規分布だけで、横軸 ticks があるもの） */
function canDrawDist(sp) {
	if (CURVE_FAMILIES.includes(String(sp.family))) return !sp.band && Array.isArray(sp.ticks) && (!sp.overlay || sp.overlay.family === "normal");
	if (!FAMILIES.includes(String(sp.family)) || sp.overlay || sp.band || sp.upto !== void 0) return false;
	return sp.family !== "poisson" && sp.family !== "geom" || sp.kmax !== void 0;
}
/** 棒の値（[k, 確率]）と期待値・図の説明の名前 */
function distPoints(sp) {
	let all, mean, name, top;
	switch (sp.family) {
		case "binom":
			all = modelPmf({
				kind: "binom",
				n: sp.n,
				p: sp.p
			});
			mean = sp.n * sp.p;
			name = `二項分布 B(${sp.n}, ${sp.p})`;
			top = sp.n;
			break;
		case "bernoulli":
			all = modelPmf({
				kind: "binom",
				n: 1,
				p: sp.p
			});
			mean = sp.p;
			name = `ベルヌーイ分布（p＝${sp.p}）`;
			top = 1;
			break;
		case "poisson":
			top = sp.kmax;
			all = poissonPmf(sp.lam, top);
			mean = sp.lam;
			name = `ポアソン分布（λ＝${sp.lam}）`;
			break;
		case "geom": {
			const r = sp.r ?? 1;
			top = sp.kmax;
			all = negbinomPmf(r, sp.p, top);
			mean = r / sp.p;
			name = r === 1 ? `幾何分布（p＝${sp.p}）` : `負の二項分布（r＝${r}、p＝${sp.p}）`;
			break;
		}
		case "hyper":
			all = modelPmf({
				kind: "hyper",
				n: sp.n,
				total: sp.N,
				success: sp.K
			});
			mean = sp.n * sp.K / sp.N;
			name = `超幾何分布（${sp.N}個のうち当たり${sp.K}個から${sp.n}個取る）`;
			top = sp.n;
	}
	const k0 = sp.kmin ?? (sp.family === "geom" ? sp.r ?? 1 : 0), k1 = sp.kmax ?? top;
	const pmf = [];
	for (let k = k0; k <= k1; k++) pmf.push([k, all[k] ?? 0]);
	return {
		pmf,
		mean,
		name
	};
}
function drawDist(sp, theme = "file") {
	if (!canDrawDist(sp)) throw new Error(`この設定はまだ描けない：${JSON.stringify(sp)}`);
	return CURVE_FAMILIES.includes(sp.family) ? drawCurve(sp, theme) : drawBars$1(sp, theme);
}
function drawBars$1(sp, theme) {
	const c = new Canvas(theme);
	const unit = sp.unit ?? "";
	let y = 8;
	if (sp.title) y = c.para(8, 22, sp.title, 344, 13.5, "ink", "bold") - 8;
	const top = y + 26, base = y + 190, left = 20, right = 340;
	const { pmf, mean, name } = distPoints(sp);
	const lo = pmf[0][0] - .5, hi = pmf[pmf.length - 1][0] + .5;
	const X = (v) => left + (v - lo) / (hi - lo) * 320;
	const pmax = Math.max(...pmf.map((q) => q[1]));
	const scale = (base - top - 18) / pmax;
	const slot = 320 / pmf.length;
	const bw = Math.min(40, slot * .62);
	const dec = sp.decimals ?? 2;
	const hl = new Set(sp.highlight ?? []);
	c.line(left, base, right, base, "ink-2", 1);
	const em = (t) => [...t].reduce((w, ch) => w + (ch.charCodeAt(0) < 8192 ? .6 : 1), 0) * 11.5;
	const widest = Math.max(...pmf.map(([x]) => em(`${num(x)}${unit}`)));
	const every = Math.max(1, Math.ceil(pmf.length / 12), Math.ceil((widest + 6) / slot));
	for (const [x, q] of pmf) {
		const cx = X(x);
		c.rect(cx - bw / 2, base - q * scale, bw, q * scale, hl.has(x) ? "data-hi" : "data-1-soft", 3);
		if (q * scale > 1.5 && pmf.length <= 12 || hl.has(x)) c.add(`<text x="${cx.toFixed(1)}" y="${(base - q * scale - 5).toFixed(1)}" font-size="${c.fs(11.5)}"${c.paint({
			fill: "ink",
			stroke: c.halo
		})} text-anchor="middle" stroke-width="4" paint-order="stroke">${q.toFixed(dec)}</text>`);
		const nearHl = [...hl].some((h) => h !== x && Math.abs(h - x) < every);
		if (hl.has(x) || (x - pmf[0][0]) % every === 0 && !nearHl) c.text(cx, base + 15, `${num(x)}${unit}`, 11.5, "ink-2", "middle");
	}
	if (sp.mark_mean ?? true) {
		const mx = X(mean);
		c.add(`<path d="M${mx.toFixed(1)},${base + 20} l-7,12 h14 z"${c.paint({ fill: "data-hi" })}/>`);
		c.text(mx, base + 46, `期待値 ${num(Number(mean.toFixed(2)))}${unit}`, 12, "data-hi", "middle", "bold");
	}
	y = base + 58;
	if (sp.label) {
		c.rect(8, y + 2, 12, 12, "data-1-soft", 2);
		c.text(24, y + 12, sp.label, 12, "ink-2");
		y += 20;
		for (const line of sp.lines ?? []) {
			c.text(8, y + 12, line, 12.5, "ink");
			y += 20;
		}
		if (sp.maxdiff !== void 0) {
			const d = sp.decimals ?? 3;
			const md = sp.maxdiff < 10 ** -d ? `${(10 ** -d).toFixed(d)}未満` : sp.maxdiff.toFixed(d);
			c.text(8, y + 12, `${sp.maxdiff_label ?? "棒どうしの差の最大"} ${md}`, 12.5, "ink", "start", "bold");
			y += 20;
		}
	}
	if (sp.note) y = c.para(8, y + 10, sp.note, 344, 12.5, "ink-2");
	const most = pmf.reduce((b, q) => q[1] > b[1] + 1e-12 ? q : b, pmf[0]);
	return c.done(y + 6, `${name} の棒。いちばん高いのは ${num(most[0])}${unit}、期待値は ${num(Number(mean.toFixed(2)))}${unit}`);
}
// packages/ui/src/draw/relate.ts
function stats(pts) {
	const n = pts.length;
	const mx = pts.reduce((t, p) => t + p[0], 0) / n, my = pts.reduce((t, p) => t + p[1], 0) / n;
	let sxy = 0, sxx = 0, syy = 0;
	for (const [a, b] of pts) {
		sxy += (a - mx) * (b - my);
		sxx += (a - mx) ** 2;
		syy += (b - my) ** 2;
	}
	const b1 = sxy / sxx;
	return {
		n,
		mx,
		my,
		sxy,
		sxx,
		syy,
		b1,
		a1: my - b1 * mx,
		r: sxy / Math.sqrt(sxx * syy)
	};
}
/** 枠・目盛り・軸の線（教材の scatter と同じ。端の点が枠に重ならないよう内側に余白 P） */
function frame(c, sp, y0) {
	const L = 40, R = 346, T = y0 + 20, B = T + 210, P = 12;
	const xs = sp.x, ys = sp.y;
	const X = (v) => 52 + (v - xs.lo) / (xs.hi - xs.lo) * 282;
	const Y = (v) => B - P - (v - ys.lo) / (ys.hi - ys.lo) * (B - T - 24);
	for (let t = Math.trunc(ys.lo); t <= Math.trunc(ys.hi); t += ys.step ?? 1) {
		c.line(L, Y(t), R, Y(t), "line", 1);
		c.text(34, Y(t) + 4, num(t), 11, "ink-2", "end");
	}
	for (let t = Math.trunc(xs.lo); t <= Math.trunc(xs.hi); t += xs.step ?? 1) c.text(X(t), B + 15, num(t), 11, "ink-2", "middle");
	c.line(L, B, R, B, "ink-2", 1);
	return {
		L,
		R,
		T,
		B,
		X,
		Y
	};
}
function scatterFit(sp, theme) {
	const c = new Canvas(theme);
	let y = 8;
	if (sp.title) y = c.para(8, 22, sp.title, 344, 13.5, "ink", "bold") - 8;
	const { L, R, T, B, X, Y } = frame(c, sp, y);
	const cols = [
		"data-1",
		"data-hi",
		"data-2"
	], dashes = [
		void 0,
		"6 4",
		"2 3"
	];
	const lines = [];
	(sp.sets ?? []).forEach((st, k) => {
		const pts = st.adjust !== void 0 ? st.points.map(([a, z, v]) => [a, v - st.adjust * z]) : st.points.map(([a, b]) => [a, b]);
		const s = stats(pts);
		const col = cols[k % 3], dash = dashes[k % 3];
		c.line(X(sp.x.lo), Y(s.a1 + s.b1 * sp.x.lo), X(sp.x.hi), Y(s.a1 + s.b1 * sp.x.hi), col, 2, dash);
		for (const [a, b] of pts) if (k % 2) c.add(`<rect x="${f1(X(a) - 4)}" y="${f1(Y(b) - 4)}" width="8" height="8"${c.paint({ fill: col })}/>`);
		else c.circle(X(a), Y(b), 4.5, col);
		const ratio = Math.sqrt(s.syy / s.sxx);
		lines.push([
			col,
			dash,
			k % 2 === 1,
			sp.slope_only ? `${st.label}：傾き ${num(Number(s.b1.toFixed(2)))}` : `${st.label}：相関係数 ${num(Number(s.r.toFixed(2)))}×標準偏差の比 ${num(Number(ratio.toFixed(2)))}＝傾き ${num(s.b1)}`
		]);
	});
	y = B + 34;
	c.text(R, y, sp.x.label, 11.5, "ink-2", "end");
	c.text(L, T - 4, sp.y.label, 11.5, "ink-2");
	y += 12;
	for (const [col, dash, sq, t] of lines) {
		c.line(10, y + 4, 30, y + 4, col, 2.5, dash);
		if (sq) c.add(`<rect x="36.0" y="${f1(y)}" width="8" height="8"${c.paint({ fill: col })}/>`);
		else c.circle(40, y + 4, 4.5, col);
		y = c.para(50, y + 8, t, 302, 12.5, "ink") + 2;
	}
	if (sp.note) y = c.para(8, y + 4, sp.note, 344, 12.5, "ink-2");
	return c.done(y + 6, `散布図と回帰直線（${(sp.sets ?? []).map((s) => s.label).join("・")}）`);
}
function drawScatter(sp, theme = "file") {
	if (sp.show === "fit") return scatterFit(sp, theme);
	const c = new Canvas(theme);
	const pts = sp.points;
	const s = stats(pts);
	let y = 8;
	if (sp.title) y = c.para(8, 22, sp.title, 344, 13.5, "ink", "bold") - 8;
	const { L, R, T, B, X, Y } = frame(c, sp, y);
	const mode = sp.show ?? "cov";
	const lines = [];
	if (mode === "cov") {
		for (const [a, b] of pts) {
			const pr = (a - s.mx) * (b - s.my);
			if (pr === 0) continue;
			const col = pr > 0 ? "data-hi" : "data-1";
			const [x0, x1] = [X(s.mx), X(a)].sort((p, q) => p - q), [y0, y1] = [Y(s.my), Y(b)].sort((p, q) => p - q);
			c.add(`<rect x="${f1(x0)}" y="${f1(y0)}" width="${f1(x1 - x0)}" height="${f1(y1 - y0)}"${c.paint({
				fill: col,
				stroke: col
			})} fill-opacity="0.18" stroke-width="1"/>`);
		}
		c.line(X(s.mx), T, X(s.mx), B, "ink-2", 1.5, "5 4");
		c.line(L, Y(s.my), R, Y(s.my), "ink-2", 1.5, "5 4");
		lines.push(sp.unbiased ? `平均の点（${num(s.mx)}, ${num(s.my)}）・偏差の積の和 ${num(s.sxy)}・共分散（n−1 で割る）${num(s.sxy / (s.n - 1))}` : `平均の点（${num(s.mx)}, ${num(s.my)}）・偏差の積の平均（共分散）${num(s.sxy / s.n)}`);
		lines.push("右上・左下の長方形は偏差の積が正（同じ向き）、左上・右下は負（逆の向き）");
	} else {
		c.line(L, Y(s.my), R, Y(s.my), "ink-2", 1.5, "5 4");
		c.line(X(sp.x.lo), Y(s.a1 + s.b1 * sp.x.lo), X(sp.x.hi), Y(s.a1 + s.b1 * sp.x.hi), "data-1", 2);
		let sst = 0, sse = 0;
		for (const [a, b] of pts) {
			const f = s.a1 + s.b1 * a;
			sst += (b - s.my) ** 2;
			sse += (b - f) ** 2;
			c.line(X(a) - 4, Y(b), X(a) - 4, Y(s.my), "ink-3", 2, "3 3");
			c.line(X(a) + 4, Y(b), X(a) + 4, Y(f), "data-hi", 2.5);
		}
		if (sp.values ?? true) {
			lines.push(`点線（各点の左）：平均 ${num(s.my)} からの偏差。2乗の和 ${num(sst)}`);
			lines.push(`実線（各点の右）：直線からの残差。2乗の和 ${num(Number(sse.toFixed(4)))}`);
		} else {
			lines.push("点線（各点の左）：平均からの偏差。2乗の和が SST");
			lines.push("実線（各点の右）：直線からの残差。2乗の和が SSE");
		}
		if (sp.r2) lines.push(`R²＝1−SSE÷SST＝${num(Number((1 - sse / sst).toFixed(4)))}、相関係数 r＝${num(Number(s.r.toFixed(4)))} の2乗と同じ`);
	}
	for (const [a, b] of pts) c.circle(X(a), Y(b), 4.5, "ink");
	y = B + 34;
	c.text(R, y, sp.x.label, 11.5, "ink-2", "end");
	c.text(L, T - 4, sp.y.label, 11.5, "ink-2");
	y += 12;
	for (const t of lines) y = c.para(8, y + 8, t, 344, 12.5, "ink") + 2;
	if (sp.note) y = c.para(8, y + 4, sp.note, 344, 12.5, "ink-2");
	return c.done(y + 6, `散布図（${pts.length}点）。相関係数 ${num(Number(s.r.toFixed(2)))}`);
}
function drawLine(sp, theme = "file") {
	const c = new Canvas(theme);
	const series = sp.series.map((s) => ({ ...s }));
	const first = series[0].values;
	const labels = sp.labels ?? first.map((_, i) => String(i + 1));
	const extra = [];
	if (sp.geom) {
		const m = first.length - 1, g = (first[m] / first[0]) ** (1 / m);
		const r = Number(((g - 1) * 100).toFixed(2));
		const rate = (r > 0 ? "＋" : r < 0 ? "−" : "") + num(Math.abs(r));
		extra.push({
			label: `毎期 ${g.toFixed(4).replace(/0+$/, "").replace(/\.$/, "")}倍（${rate}%）の線（倍率の幾何平均）`,
			values: Array.from({ length: m + 1 }, (_, i) => first[0] * g ** i),
			dash: "6 4"
		});
	}
	if (sp.smooth !== void 0) {
		const a = sp.smooth, sm = [first[0]];
		for (const x of first.slice(1)) sm.push(a * x + (1 - a) * sm[sm.length - 1]);
		extra.push({
			label: `指数平滑（α＝${num(a)}）`,
			values: sm,
			dash: "6 4"
		});
	}
	if (sp.ma !== void 0) {
		const h = (sp.ma - 1) / 2;
		const mv = first.map((_, i) => i < h || i + h >= first.length ? NaN : first.slice(i - h, i + h + 1).reduce((t, v) => t + v, 0) / sp.ma);
		extra.push({
			label: `中央${sp.ma}点移動平均`,
			values: mv,
			dash: "6 4"
		});
	}
	const all = [...series, ...extra];
	const allv = all.flatMap((s) => s.values).filter(Number.isFinite);
	if (sp.ref !== void 0) allv.push(sp.ref);
	let lo = Math.min(...allv), hi = Math.max(...allv);
	if (sp.zero) lo = 0;
	const pad = (hi - lo) * .15 || 1;
	lo -= sp.zero ? 0 : pad;
	hi = sp.max !== void 0 && sp.max >= hi ? sp.max : hi + pad;
	let y = 8;
	if (sp.title) y = c.para(8, 22, sp.title, 344, 13.5, "ink", "bold") - 8;
	const top = y + 22, base = y + 170, n = labels.length;
	const X = (i) => 30 + i * 300 / Math.max(1, n - 1);
	const Y = (v) => base - (v - lo) / (hi - lo) * (base - top);
	c.line(16, base, 344, base, "ink-2", 1);
	if (sp.ref !== void 0) c.line(16, Y(sp.ref), 344, Y(sp.ref), "ink-2", 1, "3 3");
	const colors = [
		"data-1",
		"data-hi",
		"data-2"
	];
	const above = (k, i) => {
		const v = all[k].values[i], py = Y(v);
		if (py + 19 > base - 6) return true;
		if (sp.ref !== void 0 && Math.abs(py - 13 - Y(sp.ref)) < 8) return false;
		return !all.some((o, j) => {
			const u = o.values[i];
			return j !== k && u !== void 0 && Number.isFinite(u) && u > v && py - Y(u) < 18;
		});
	};
	const solid = series.length, same = (a, b) => a.some((v, i) => i + 1 < a.length && v === b[i] && a[i + 1] === b[i + 1] && Number.isFinite(v)), widthOf = (k) => k < solid ? 2.5 + 2 * series.slice(k + 1).filter((o) => !o.dash && same(series[k].values, o.values)).length : 2.5;
	all.forEach((s, k) => {
		const col = colors[k % 3], w = widthOf(k);
		const pts = s.values.map((v, i) => [
			X(i),
			Y(v),
			i
		]).filter(([, , i]) => Number.isFinite(s.values[i]));
		c.add(`<polyline points="${pts.map(([px, py]) => `${f1(px)},${f1(py)}`).join(" ")}" fill="none"${c.paint({ stroke: col })} stroke-width="${w}"${s.dash ? ` stroke-dasharray="${s.dash}"` : ""} stroke-linejoin="round"/>`);
		pts.forEach(([px, py, i]) => {
			c.circle(px, py, 4 + (w - 2.5) / 2, col);
			if (k === 0 || (s.show_values ?? true)) c.add(`<text x="${f1(px)}" y="${f1(above(k, i) ? py - 9 : py + 19)}" font-size="${c.fs(12)}"${c.paint({
				fill: "ink",
				stroke: c.halo
			})} text-anchor="middle" font-weight="bold" stroke-width="4" paint-order="stroke">${esc(num(Number(s.values[i].toFixed(2))))}</text>`);
		});
	});
	const em = (t) => [...t].reduce((w, ch) => w + (ch.charCodeAt(0) < 8192 ? .6 : 1), 0) * 11.5;
	labels.forEach((t, i) => {
		const half = em(t) / 2;
		if (X(i) - half < 8) c.text(8, base + 16, t, 11.5, "ink-2", "start");
		else if (X(i) + half > 352) c.text(352, base + 16, t, 11.5, "ink-2", "end");
		else c.text(X(i), base + 16, t, 11.5, "ink-2", "middle");
	});
	y = base + 32;
	all.forEach((s, k) => {
		c.line(10, y - 4, 30, y - 4, colors[k % 3], widthOf(k), s.dash);
		y = c.para(36, y, s.label ?? "", 316, 12, "ink-2");
	});
	if (sp.ref !== void 0) {
		c.line(10, y - 4, 30, y - 4, "ink-2", 1, "3 3");
		y = c.para(36, y, `基準の値（${num(sp.ref)}）`, 316, 12, "ink-2");
	}
	if (sp.note) y = c.para(8, y + 4, sp.note, 344, 12.5, "ink-2");
	return c.done(y + 6, `折れ線（${labels.join("・")}）`);
}
// packages/ui/src/draw/qual.ts
/** 分類の色の順（帯・円で共通。figures.py の bands の BLUE・SOFT・ORANGE・VIOLET に AQUA を足した） */
const CAT_COLORS = [
	"data-1",
	"data-2",
	"data-3",
	"data-1-soft",
	"ink-3"
];
const catColor = (j) => CAT_COLORS[j % CAT_COLORS.length];
/** 数に文字のふちを付けて書く（棒・帯の上でも読めるように） */
function label(c, x, y, t, size, color, width = 4) {
	c.add(`<text x="${f1(x)}" y="${f1(y)}" font-size="${c.fs(size)}"${c.paint({
		fill: color,
		stroke: c.halo
	})} stroke-width="${width}" paint-order="stroke" text-anchor="middle" font-weight="bold">${esc(t)}</text>`);
}
function drawBars(sp, theme = "file") {
	const c = new Canvas(theme);
	const data = sp.bars;
	const unit = sp.unit ?? "";
	const vmax = Math.max(...data.map(([, v]) => v)), base = 196, left = 16, right = 344;
	const fmt = (v) => sp.decimals !== void 0 ? v.toFixed(sp.decimals) : num(v);
	if (sp.title) c.para(8, 20, sp.title, sp.mean ? 230 : 344, 13.5, "ink", "bold");
	const T0 = data.reduce((a, [, v]) => a + v, 0);
	const scale = 134 / (sp.cumulative ? T0 : vmax);
	const n = data.length;
	const slot = 328 / n;
	const bw = Math.min(44, slot * .6);
	c.line(left, base, right, base, "ink-2", 1);
	const vals = data.map(([, v]) => v);
	if (sp.ref) {
		const ry = base - sp.ref.value * scale;
		c.line(left, ry, right, ry, "ink", 1.4, "5 4");
	}
	const hi = Math.max(...vals), lo = Math.min(...vals);
	data.forEach(([lab, v], i) => {
		const cx = left + slot * (i + .5);
		const color = sp.mark_extremes && (v === hi || v === lo) ? "data-1" : "data-1-soft";
		c.rect(cx - bw / 2, base - v * scale, bw, v * scale, color, 3);
		label(c, cx, base - v * scale - 6, fmt(v) + unit, 12.5, "ink");
		wrap(lab, slot - 4, 11.5).forEach((ln, k) => c.text(cx, 212 + k * 14, ln, 11.5, "ink-2", "middle"));
	});
	(sp.between ?? []).forEach((lab, i) => {
		const x = left + slot * (i + 1);
		const yv = base - Math.max(data[i][1], data[i + 1][1]) * scale - 26;
		label(c, x, yv, lab, 12.5, "data-hi");
	});
	if (sp.cumulative) {
		const T = T0;
		let acc = 0;
		const pts = data.map(([, v], i) => {
			acc += v;
			return [left + slot * (i + .5), base - acc / T * 134];
		});
		c.add(`<polyline points="${pts.map(([x, y]) => `${f1(x)},${f1(y)}`).join(" ")}" fill="none"${c.paint({ stroke: "data-hi" })} stroke-width="2"/>`);
		acc = 0;
		data.forEach(([, v], i) => {
			acc += v;
			const [x, y] = pts[i];
			c.circle(x, y, 3.5, "data-hi");
			label(c, Math.min(x + slot * .5, 340), y - 6, `${Math.round(acc / T * 100)}%`, 11.5, "data-hi", 3);
		});
	}
	if (sp.mean) {
		const m = vals.reduce((a, b) => a + b, 0) / n;
		const my = base - m * scale;
		c.line(left, my, right, my, "data-hi", 2, "6 4");
		c.line(232, 15, 256, 15, "data-hi", 2, "6 4");
		c.text(right, 20, `平均 ${fmt(m)}${unit}`, 12.5, "data-hi", "end", "bold");
	}
	let y = 212 + 14 * Math.max(...data.map(([lab]) => wrap(lab, slot - 4, 11.5).length)) + 8;
	if (sp.mark_extremes) y = c.para(8, y, `最大 ${fmt(hi)}${unit} ÷ 最小 ${fmt(lo)}${unit} ≒ ${(hi / lo).toFixed(1)}倍`, 344, 13, "ink", "bold");
	if (sp.cumulative) {
		y = c.para(8, y + 2, "棒：度数（多い順）", 344, 12, "ink-2");
		y = c.para(8, y, "折れ線：その分類までの累積の割合", 344, 12, "data-hi");
	}
	if (sp.note) y = c.para(8, y + 2, sp.note, 344, 12.5, "ink-2");
	return c.done(y + 4, sp.title ?? `棒グラフ：${data.map(([l, v]) => `${l} ${fmt(v)}${unit}`).join("、")}`);
}
function drawBands(sp, theme = "file") {
	const { rows, cats } = sp;
	const withTotal = sp.total !== false;
	const tot = cats.map((_, j) => rows.reduce((a, r) => a + r[1][j], 0));
	const all = withTotal ? [...rows, [sp.total_label ?? "全体", tot]] : rows;
	const c = new Canvas(theme), left = 64, bh = 30, gap = 14;
	let lx = 8, ly = 22;
	cats.forEach((name, j) => {
		const w = 19 + [...name].reduce((t, ch) => t + (ch.codePointAt(0) < 8192 ? .55 : 1), 0) * c.fs(12) + 14;
		if (lx + w > 352 && lx > 8) {
			lx = 8;
			ly += 20;
		}
		c.rect(lx, ly - 12, 14, 14, catColor(j), 2);
		c.text(lx + 19, ly, name, 12, "ink");
		lx += w;
	});
	const top = ly + 12;
	const cut = [];
	const T = tot.reduce((a, b) => a + b, 0);
	let acc = 0;
	for (const v of tot.slice(0, -1)) {
		acc += v;
		cut.push(acc / T);
	}
	all.forEach(([name, vals], i) => {
		const isTotal = withTotal && i === rows.length;
		const y = top + i * 44 + (isTotal ? gap : 0);
		const n = vals.reduce((a, b) => a + b, 0);
		c.text(56, y + bh / 2 + 5, name, 12.5, "ink", "end", isTotal ? "bold" : void 0);
		let x = left;
		vals.forEach((v, j) => {
			const w = 280 * v / n;
			c.rect(x, y, w, bh, catColor(j), 0, .85);
			if (j > 0) c.line(x, y, x, y + bh, c.halo, 1.5);
			if (w > 30) label(c, x + w / 2, y + bh / 2 + 5, `${num(Math.round(v / n * 1e3) / 10)}%`, 12.5, "ink", 3);
			x += w;
		});
	});
	const ybot = top + all.length * 44 + gap;
	if (withTotal) for (const q of cut) {
		const x = left + 280 * q;
		c.line(x, top - 4, x, ybot - gap, "ink", 1.4, "4 3");
	}
	let y = ybot + 4;
	for (const ln of sp.lines ?? []) y = c.para(8, y, ln, 344, 12.5, "ink");
	return c.done(y + 4, `帯グラフ：${all.map(([n]) => n).join("・")}の内訳（${cats.join("・")}）`);
}
/** 円グラフ：12時から時計回りに、分類の順に扇形を並べる。割合（中心角）は合計で割って求める。
*  25° 以上の扇形には割合を中に書き、凡例には名前・量・割合を1行ずつ書く（色だけで伝えない。画面の原則 7） */
function drawPie(sp, theme = "file") {
	const c = new Canvas(theme);
	const parts = sp.parts;
	if (parts.some(([, v]) => v < 0)) throw new Error("円グラフの量は 0 以上だけ");
	const T = parts.reduce((a, [, v]) => a + v, 0);
	if (!(T > 0)) throw new Error("円グラフの合計が 0");
	let y = 8;
	if (sp.title) y = c.para(8, 22, sp.title, 344, 13.5, "ink", "bold");
	const r = 78, cx = 104, cy = y + r + 12;
	let a0 = -Math.PI / 2;
	const pt = (a, rr = r) => `${f1(cx + rr * Math.cos(a))} ${f1(cy + rr * Math.sin(a))}`;
	parts.forEach(([, v], j) => {
		const a1 = a0 + 2 * Math.PI * v / T;
		if (v > 0) {
			if (v === T) c.circle(cx, cy, r, catColor(j));
			else {
				const big = a1 - a0 > Math.PI ? 1 : 0;
				c.add(`<path d="M${f1(cx)} ${f1(cy)} L${pt(a0)} A${r} ${r} 0 ${big} 1 ${pt(a1)} Z"${c.paint({
					fill: catColor(j),
					stroke: c.halo
				})} stroke-width="1.5"/>`);
			}
			if ((a1 - a0) * 180 / Math.PI >= 25) {
				const am = (a0 + a1) / 2;
				const [lx, ly] = pt(am, r * .62).split(" ").map(Number);
				label(c, lx, ly + 5, `${Math.round(v / T * 100)}%`, 12.5, "ink", 3);
			}
		}
		a0 = a1;
	});
	const lx = 204;
	parts.forEach(([name, v], j) => {
		const ly = cy - parts.length * 20 / 2 + j * 20 + 10;
		c.rect(lx, ly - 11, 12, 12, catColor(j), 2);
		const amount = sp.unit ? ` ${num(v)}${sp.unit}` : "";
		c.text(221, ly, `${name}${amount}（${num(Math.round(v / T * 1e3) / 10)}%）`, 11.5, "ink");
	});
	y = cy + r + 16;
	if (sp.unit) y = c.para(8, y + 4, `全体 ${num(T)}${sp.unit}`, 344, 12.5, "ink-2");
	if (sp.note) y = c.para(8, y + 2, sp.note, 344, 12.5, "ink-2");
	return c.done(y + 4, sp.title ?? `円グラフ：${parts.map(([n, v]) => `${n} ${Math.round(v / T * 100)}%`).join("、")}`);
}
// packages/ui/src/draw/data.ts
/** 5つの数と柵（engine の fiveNum。教材と同じ求め方：半分ずつの中央値。stats2-course の issue 673 で engine へ寄せた） */
const five = fiveNum;
function box(c, F, y, X, color, o) {
	if (o.label) c.text(8, y - 22, o.label, 12.5, "ink", "start", "bold");
	if (o.fence) for (const v of [F.lo, F.hi]) c.line(X(v), y - 16, X(v), y + 16, "bad", 1.2, "3 3");
	c.line(X(F.wlo), y, X(F.q1), y, color, 2);
	c.line(X(F.q3), y, X(F.whi), y, color, 2);
	for (const v of [F.wlo, F.whi]) c.line(X(v), y - 7, X(v), y + 7, color, 2);
	const bw = Math.max(1, X(F.q3) - X(F.q1));
	c.rect(X(F.q1), y - 11, bw, 22, color, 3, .15);
	c.add(`<rect x="${f1(X(F.q1))}" y="${y - 11}" width="${f1(bw)}" height="22" rx="3" fill="none"${c.paint({ stroke: color })} stroke-width="2"/>`);
	c.line(X(F.q2), y - 11, X(F.q2), y + 11, color, 3);
	for (const v of F.out) c.circle(X(v), y, 4.5, "surface", "bad", 2);
	if (o.mean !== void 0) {
		const m = X(o.mean);
		c.add(`<path d="M${f1(m)} ${y + 13} l-5 8 h10 z"${c.paint({ fill: "ink" })}/>`);
		c.text(m, y + 32, `平均 ${num(Number(o.mean.toFixed(2)))}`, 11, "ink", "middle");
	}
}
function axis(c, lo, hi, y, step, X) {
	c.line(16, y, 344, y, "ink-2", 1);
	for (let t = lo; t <= hi + 1e-9; t += step) c.text(X(t), y + 15, num(t), 11, "ink-2", "middle");
}
function drawHist(sp, theme = "file") {
	const c = new Canvas(theme);
	let cls;
	if (sp.data) {
		const w = sp.width, top = Math.max(...sp.data);
		cls = [];
		for (let a = sp.start; a <= top; a += w) cls.push([
			a,
			a + w,
			sp.data.filter((x) => a <= x && x < a + w).length
		]);
	} else cls = sp.classes;
	const dens = sp.density ?? false;
	const lo = cls[0][0], hi = cls[cls.length - 1][1];
	const X = (v) => 16 + (v - lo) / (hi - lo) * 328;
	let y = 8;
	if (sp.title) y = c.para(8, 22, sp.title, 344, 13.5, "ink", "bold") - 8;
	const top = y + 26, base = y + 170;
	const hts = cls.map(([a, b, n]) => dens ? n / (b - a) : n);
	const mx = Math.max(...hts) || 1;
	const total = cls.reduce((t, q) => t + q[2], 0);
	cls.forEach(([a, b, n], i) => {
		const hh = hts[i] / mx * (base - top - 18);
		c.rect(X(a), base - hh, X(b) - X(a) - 1.5, hh, sp.mark === i ? "data-hi" : "data-1", 0, .8);
		const lab = dens ? num(Number(hts[i].toFixed(3))) : String(n);
		c.add(`<text x="${f1((X(a) + X(b)) / 2)}" y="${f1(base - hh - 5)}" font-size="${c.fs(12)}"${c.paint({
			fill: "ink",
			stroke: c.halo
		})} text-anchor="middle" font-weight="bold" stroke-width="4" paint-order="stroke">${esc(lab)}</text>`);
	});
	const ticks = [...new Set(cls.flatMap(([a, b]) => [a, b]))].sort((a, b) => a - b);
	c.line(16, base, 344, base, "ink-2", 1);
	for (const t of ticks) c.text(X(t), base + 15, num(t), 11, "ink-2", "middle");
	y = base + 24;
	if (sp.axis_label) {
		c.text(344, base + 31, sp.axis_label, 11, "ink-2", "end");
		y = base + 46;
	}
	if (dens) {
		y += 8;
		for (const [a, b, n] of cls) y = c.para(8, y + 4, `${num(a)}〜${num(b)}：度数${n}÷幅${num(b - a)}${Math.abs(n / (b - a) - Number((n / (b - a)).toFixed(3))) < 1e-12 ? "＝" : "≒"}高さ${num(Number((n / (b - a)).toFixed(3)))}（面積＝${n}）`, 344, 12.5, "ink");
	} else if (sp.cumulative) {
		y += 8;
		let cum = 0;
		const row = cls.map(([, b, n]) => {
			cum += n;
			return `${num(b)}未満 ${(cum / total).toFixed(2)}`;
		});
		y = c.para(8, y + 4, "累積相対度数：" + row.join("、"), 344, 12.5, "ink");
	}
	if (sp.box) {
		const F = five(sp.box);
		y += 40;
		box(c, F, y, X, "data-hi", { fence: true });
		y += 26;
		y = c.para(8, y + 10, `箱ひげ図：Q₁ ${num(F.q1)}・中央値 ${num(F.q2)}・Q₃ ${num(F.q3)}。柵 ${num(F.lo)}〜${num(F.hi)} の外（○）が外れ値候補`, 344, 12, "ink-2");
	}
	if (sp.note) y = c.para(8, y + 10, sp.note, 344, 12.5, "ink-2");
	const most = cls.reduce((b, q) => q[2] > b[2] ? q : b, cls[0]);
	return c.done(y + 6, `ヒストグラム（${cls.length}階級・全部で ${total}）。いちばん多いのは ${num(most[0])}〜${num(most[1])}`);
}
function drawBoxplot(sp, theme = "file") {
	const c = new Canvas(theme);
	const Fs = sp.rows.map((r) => five(r.data));
	const step = sp.step ?? 10;
	let lo = sp.lo ?? Math.min(...sp.rows.flatMap((r) => r.data));
	let hi = sp.hi ?? Math.max(Math.max(...sp.rows.flatMap((r) => r.data)), sp.fence ? Math.max(...Fs.map((F) => F.hi)) : 0);
	lo = step * Math.floor(lo / step);
	hi = step * Math.ceil(hi / step);
	const X = (v) => 16 + (v - lo) / (hi - lo) * 328;
	let y = 8;
	if (sp.title) y = c.para(8, 22, sp.title, 344, 13.5, "ink", "bold") - 8;
	y += 38;
	sp.rows.forEach((r, i) => {
		const mean = sp.mean ? Fs[i].mean : void 0;
		box(c, Fs[i], y, X, "data-1", {
			fence: sp.fence,
			label: r.label,
			mean
		});
		y += mean !== void 0 ? 64 : 52;
	});
	axis(c, lo, hi, y - 22, step, X);
	y += 6;
	sp.rows.forEach((r, i) => {
		const F = Fs[i];
		const head = r.label ? `${r.label}：` : "";
		y = c.para(8, y + 4, `${head}Q₁ ${num(F.q1)}・中央値 ${num(F.q2)}・Q₃ ${num(F.q3)}` + (sp.iqr === false ? "" : `・IQR ${num(F.iqr)}`), 344, 12.5, "ink");
		if (sp.fence) {
			const out = F.out.map(num).join("・") || "なし";
			y = c.para(8, y, `柵 ${num(F.lo)} と ${num(F.hi)} → 外れ値候補：${out}`, 344, 12.5, F.out.length ? "bad" : "ink-2");
		}
	});
	if (sp.note) y = c.para(8, y + 4, sp.note, 344, 12.5, "ink-2");
	const F = Fs[0];
	return c.done(y + 6, `箱ひげ図。Q₁ ${num(F.q1)}・中央値 ${num(F.q2)}・Q₃ ${num(F.q3)}`);
}
/** 代表値の位置：点を数直線に積み、平均・中央値・最頻値に縦線（名前は下の凡例） */
function drawCenters(sp, theme = "file") {
	const c = new Canvas(theme);
	const d = [...sp.data].sort((a, b) => a - b), n = d.length;
	const lo = sp.lo ?? d[0], hi = sp.hi ?? d[n - 1];
	const X = (v) => 24 + (v - lo) / (hi - lo) * 312;
	const mean = dataMean(d);
	const med = dataMedian(d);
	const cnt = /* @__PURE__ */ new Map();
	for (const v of d) cnt.set(v, (cnt.get(v) ?? 0) + 1);
	const top = Math.max(...cnt.values());
	const modes = [...cnt].filter(([, k]) => k === top).map(([v]) => v);
	let y = 8;
	if (sp.title) y = c.para(8, 22, sp.title, 344, 13.5, "ink", "bold") - 8;
	const marks = [[
		"平均",
		mean,
		"data-1",
		void 0
	]];
	if (sp.median ?? true) marks.push([
		"中央値",
		med,
		"data-hi",
		"6 4"
	]);
	if (sp.mode ?? true) for (const mv of modes.sort((a, b) => a - b)) marks.push([
		"最頻値",
		mv,
		"data-2",
		"2 3"
	]);
	const base = y + 30 + 12 * top;
	const seen = /* @__PURE__ */ new Map();
	for (const v of d) {
		const k = (seen.get(v) ?? 0) + 1;
		seen.set(v, k);
		c.circle(X(v), base - 8 - (k - 1) * 12, 5, "ink-2");
	}
	for (const [, v, col, dash] of marks) c.line(X(v), y + 14, X(v), base, col, 2.5, dash);
	c.line(16, base, 344, base, "ink-2", 1);
	for (const t of sp.ticks ?? []) c.text(X(t), base + 15, num(t), 11, "ink-2", "middle");
	y = base + 22;
	for (const [name, v, col, dash] of marks) {
		c.line(10, y + 10, 30, y + 10, col, 2.5, dash);
		c.text(36, y + 14, `${name} ${num(Number(v.toFixed(2)))}`, 12, "ink-2");
		y += 18;
	}
	if (sp.axis_label) y = c.para(8, y + 14, sp.axis_label, 344, 12, "ink-2");
	if (sp.note) y = c.para(8, y + 4, sp.note, 344, 12.5, "ink-2");
	return c.done(y + 6, `${n}個の値の点。平均 ${num(Number(mean.toFixed(2)))}・中央値 ${num(med)}・最頻値 ${modes.map(num).join("と")}`);
}
/** データの図を描く（type で選ぶ） */
function drawData(sp, theme = "file") {
	if (sp.type === "hist") return drawHist(sp, theme);
	if (sp.type === "boxplot") return drawBoxplot(sp, theme);
	if (sp.type === "scatter") return drawScatter(sp, theme);
	if (sp.type === "line") return drawLine(sp, theme);
	if (sp.type === "bars") return drawBars(sp, theme);
	if (sp.type === "bands") return drawBands(sp, theme);
	if (sp.type === "pie") return drawPie(sp, theme);
	return drawCenters(sp, theme);
}
const DATA_TYPES = [
	"hist",
	"boxplot",
	"centers",
	"scatter",
	"line",
	"bars",
	"bands",
	"pie"
];
export { CAT_COLORS, DATA_TYPES, canDrawDist, densityOf, distPoints, drawBands, drawBars, drawBoxplot, drawCenters, drawData, drawDist, drawHist, drawLine, drawPie, drawScatter, five, hexOf, wrap };
