// 生成物：src/site.ts・src/check.ts（と vendor の Tally）から scripts/bundle.mjs で作る。手で直さない（npm run bundle）
import { existsSync, readFileSync, readdirSync, realpathSync, statSync, writeFileSync } from "node:fs";
import { join, relative } from "node:path";
import { pathToFileURL } from "node:url";
// vendor/tally-math/tally-math.mjs
var __defProp = Object.defineProperty;
var __exportAll = (all, no_symbols) => {
	let target = {};
	for (var name in all) __defProp(target, name, {
		get: all[name],
		enumerable: true
	});
	if (!no_symbols) __defProp(target, Symbol.toStringTag, { value: "Module" });
	return target;
};
/**
*
* This class offers the possibility to calculate fractions.
* You can pass a fraction in different formats. Either as array, as double, as string or as an integer.
*
* Array/Object form
* [ 0 => <numerator>, 1 => <denominator> ]
* { n => <numerator>, d => <denominator> }
*
* Integer form
* - Single integer value as BigInt or Number
*
* Double form
* - Single double value as Number
*
* String form
* 123.456 - a simple double
* 123/456 - a string fraction
* 123.'456' - a double with repeating decimal places
* 123.(456) - synonym
* 123.45'6' - a double with repeating last place
* 123.45(6) - synonym
*
* Example:
* let f = new Fraction("9.4'31'");
* f.mul([-4, 3]).div(4.9);
*
*/
if (typeof BigInt === "undefined") BigInt = function(n) {
	if (isNaN(n)) throw new Error("");
	return n;
};
const C_ZERO = BigInt(0);
const C_ONE = BigInt(1);
const C_TWO = BigInt(2);
const C_THREE = BigInt(3);
const C_FIVE = BigInt(5);
const C_TEN = BigInt(10);
BigInt(Number.MAX_SAFE_INTEGER);
const MAX_CYCLE_LEN = 2e3;
const P$1 = {
	"s": C_ONE,
	"n": C_ZERO,
	"d": C_ONE
};
function assign(n, s) {
	try {
		n = BigInt(n);
	} catch (e) {
		throw InvalidParameter();
	}
	return n * s;
}
function ifloor(x) {
	return typeof x === "bigint" ? x : Math.floor(x);
}
function newFraction(n, d) {
	if (d === C_ZERO) throw DivisionByZero();
	const f = Object.create(Fraction.prototype);
	f["s"] = n < C_ZERO ? -C_ONE : C_ONE;
	n = n < C_ZERO ? -n : n;
	const a = gcd(n, d);
	f["n"] = n / a;
	f["d"] = d / a;
	return f;
}
const FACTORSTEPS = [
	C_TWO * C_TWO,
	C_TWO,
	C_TWO * C_TWO,
	C_TWO,
	C_TWO * C_TWO,
	C_TWO * C_THREE,
	C_TWO,
	C_TWO * C_THREE
];
function factorize(n) {
	const factors = Object.create(null);
	if (n <= C_ONE) {
		factors[n] = C_ONE;
		return factors;
	}
	const add = (p) => {
		factors[p] = (factors[p] || C_ZERO) + C_ONE;
	};
	while (n % C_TWO === C_ZERO) {
		add(C_TWO);
		n /= C_TWO;
	}
	while (n % C_THREE === C_ZERO) {
		add(C_THREE);
		n /= C_THREE;
	}
	while (n % C_FIVE === C_ZERO) {
		add(C_FIVE);
		n /= C_FIVE;
	}
	for (let si = 0, p = C_TWO + C_FIVE; p * p <= n;) {
		while (n % p === C_ZERO) {
			add(p);
			n /= p;
		}
		p += FACTORSTEPS[si];
		si = si + 1 & 7;
	}
	if (n > C_ONE) add(n);
	return factors;
}
const parse = function(p1, p2) {
	let n = C_ZERO, d = C_ONE, s = C_ONE;
	if (p1 === void 0 || p1 === null) {} else if (p2 !== void 0) {
		if (typeof p1 === "bigint") n = p1;
		else if (isNaN(p1)) throw InvalidParameter();
		else if (p1 % 1 !== 0) throw NonIntegerParameter();
		else n = BigInt(p1);
		if (typeof p2 === "bigint") d = p2;
		else if (isNaN(p2)) throw InvalidParameter();
		else if (p2 % 1 !== 0) throw NonIntegerParameter();
		else d = BigInt(p2);
		s = n * d;
	} else if (typeof p1 === "object") {
		if ("d" in p1 && "n" in p1) {
			n = BigInt(p1["n"]);
			d = BigInt(p1["d"]);
			if ("s" in p1) n *= BigInt(p1["s"]);
		} else if (0 in p1) {
			n = BigInt(p1[0]);
			if (1 in p1) d = BigInt(p1[1]);
		} else if (typeof p1 === "bigint") n = p1;
		else throw InvalidParameter();
		s = n * d;
	} else if (typeof p1 === "number") {
		if (isNaN(p1)) throw InvalidParameter();
		if (p1 < 0) {
			s = -C_ONE;
			p1 = -p1;
		}
		if (p1 % 1 === 0) n = BigInt(p1);
		else {
			let z = 1;
			let A = 0, B = 1;
			let C = 1, D = 1;
			let N = 1e7;
			if (p1 >= 1) {
				z = 10 ** Math.floor(1 + Math.log10(p1));
				p1 /= z;
			}
			while (B <= N && D <= N) {
				let M = (A + C) / (B + D);
				if (p1 === M) {
					if (B + D <= N) {
						n = A + C;
						d = B + D;
					} else if (D > B) {
						n = C;
						d = D;
					} else {
						n = A;
						d = B;
					}
					break;
				} else {
					if (p1 > M) {
						A += C;
						B += D;
					} else {
						C += A;
						D += B;
					}
					if (B > N) {
						n = C;
						d = D;
					} else {
						n = A;
						d = B;
					}
				}
			}
			n = BigInt(n) * BigInt(z);
			d = BigInt(d);
		}
	} else if (typeof p1 === "string") {
		let ndx = 0;
		let v = C_ZERO, w = C_ZERO, x = C_ZERO, y = C_ONE, z = C_ONE;
		let match = p1.replace(/_/g, "").match(/\d+|./g);
		if (match === null) throw InvalidParameter();
		if (match[ndx] === "-") {
			s = -C_ONE;
			ndx++;
		} else if (match[ndx] === "+") ndx++;
		if (match.length === ndx + 1) w = assign(match[ndx++], s);
		else if (match[ndx + 1] === "." || match[ndx] === ".") {
			if (match[ndx] !== ".") v = assign(match[ndx++], s);
			ndx++;
			if (ndx + 1 === match.length || match[ndx + 1] === "(" && match[ndx + 3] === ")" || match[ndx + 1] === "'" && match[ndx + 3] === "'") {
				w = assign(match[ndx], s);
				y = C_TEN ** BigInt(match[ndx].length);
				ndx++;
			}
			if (match[ndx] === "(" && match[ndx + 2] === ")" || match[ndx] === "'" && match[ndx + 2] === "'") {
				x = assign(match[ndx + 1], s);
				z = C_TEN ** BigInt(match[ndx + 1].length) - C_ONE;
				ndx += 3;
			}
		} else if (match[ndx + 1] === "/" || match[ndx + 1] === ":") {
			w = assign(match[ndx], s);
			y = assign(match[ndx + 2], C_ONE);
			ndx += 3;
		} else if (match[ndx + 3] === "/" && match[ndx + 1] === " ") {
			v = assign(match[ndx], s);
			w = assign(match[ndx + 2], s);
			y = assign(match[ndx + 4], C_ONE);
			ndx += 5;
		}
		if (match.length <= ndx) {
			d = y * z;
			s = n = x + d * v + z * w;
		} else throw InvalidParameter();
	} else if (typeof p1 === "bigint") {
		n = p1;
		s = p1;
		d = C_ONE;
	} else throw InvalidParameter();
	if (d === C_ZERO) throw DivisionByZero();
	P$1["s"] = s < C_ZERO ? -C_ONE : C_ONE;
	P$1["n"] = n < C_ZERO ? -n : n;
	P$1["d"] = d < C_ZERO ? -d : d;
};
function modpow(b, e, m) {
	let r = C_ONE;
	for (; e > C_ZERO; b = b * b % m, e >>= C_ONE) if (e & C_ONE) r = r * b % m;
	return r;
}
function cycleLen(n, d) {
	for (; d % C_TWO === C_ZERO; d /= C_TWO);
	for (; d % C_FIVE === C_ZERO; d /= C_FIVE);
	if (d === C_ONE) return C_ZERO;
	let rem = C_TEN % d;
	let t = 1;
	for (; rem !== C_ONE; t++) {
		rem = rem * C_TEN % d;
		if (t > MAX_CYCLE_LEN) return C_ZERO;
	}
	return BigInt(t);
}
function cycleStart(n, d, len) {
	let rem1 = C_ONE;
	let rem2 = modpow(C_TEN, len, d);
	for (let t = 0; t < 300; t++) {
		if (rem1 === rem2) return BigInt(t);
		rem1 = rem1 * C_TEN % d;
		rem2 = rem2 * C_TEN % d;
	}
	return 0;
}
function gcd(a, b) {
	if (!a) return b;
	if (!b) return a;
	while (1) {
		a %= b;
		if (!a) return b;
		b %= a;
		if (!b) return a;
	}
}
/**
* Module constructor
*
* @constructor
* @param {number|Fraction=} a
* @param {number=} b
*/
function Fraction(a, b) {
	parse(a, b);
	if (this instanceof Fraction) {
		a = gcd(P$1["d"], P$1["n"]);
		this["s"] = P$1["s"];
		this["n"] = P$1["n"] / a;
		this["d"] = P$1["d"] / a;
	} else return newFraction(P$1["s"] * P$1["n"], P$1["d"]);
}
const DivisionByZero = function() {
	return /* @__PURE__ */ new Error("Division by Zero");
};
const InvalidParameter = function() {
	return /* @__PURE__ */ new Error("Invalid argument");
};
const NonIntegerParameter = function() {
	return /* @__PURE__ */ new Error("Parameters must be integer");
};
Fraction.prototype = {
	"s": C_ONE,
	"n": C_ZERO,
	"d": C_ONE,
	/**
	* Calculates the absolute value
	*
	* Ex: new Fraction(-4).abs() => 4
	**/
	"abs": function() {
		return newFraction(this["n"], this["d"]);
	},
	/**
	* Inverts the sign of the current fraction
	*
	* Ex: new Fraction(-4).neg() => 4
	**/
	"neg": function() {
		return newFraction(-this["s"] * this["n"], this["d"]);
	},
	/**
	* Adds two rational numbers
	*
	* Ex: new Fraction({n: 2, d: 3}).add("14.9") => 467 / 30
	**/
	"add": function(a, b) {
		parse(a, b);
		return newFraction(this["s"] * this["n"] * P$1["d"] + P$1["s"] * this["d"] * P$1["n"], this["d"] * P$1["d"]);
	},
	/**
	* Subtracts two rational numbers
	*
	* Ex: new Fraction({n: 2, d: 3}).add("14.9") => -427 / 30
	**/
	"sub": function(a, b) {
		parse(a, b);
		return newFraction(this["s"] * this["n"] * P$1["d"] - P$1["s"] * this["d"] * P$1["n"], this["d"] * P$1["d"]);
	},
	/**
	* Multiplies two rational numbers
	*
	* Ex: new Fraction("-17.(345)").mul(3) => 5776 / 111
	**/
	"mul": function(a, b) {
		parse(a, b);
		return newFraction(this["s"] * P$1["s"] * this["n"] * P$1["n"], this["d"] * P$1["d"]);
	},
	/**
	* Divides two rational numbers
	*
	* Ex: new Fraction("-17.(345)").inverse().div(3)
	**/
	"div": function(a, b) {
		parse(a, b);
		return newFraction(this["s"] * P$1["s"] * this["n"] * P$1["d"], this["d"] * P$1["n"]);
	},
	/**
	* Clones the actual object
	*
	* Ex: new Fraction("-17.(345)").clone()
	**/
	"clone": function() {
		return newFraction(this["s"] * this["n"], this["d"]);
	},
	/**
	* Calculates the modulo of two rational numbers - a more precise fmod
	*
	* Ex: new Fraction('4.(3)').mod([7, 8]) => (13/3) % (7/8) = (5/6)
	* Ex: new Fraction(20, 10).mod().equals(0) ? "is Integer"
	**/
	"mod": function(a, b) {
		if (a === void 0) return newFraction(this["s"] * this["n"] % this["d"], C_ONE);
		parse(a, b);
		if (C_ZERO === P$1["n"] * this["d"]) throw DivisionByZero();
		/**
		* I derived the rational modulo similar to the modulo for integers
		*
		* https://raw.org/book/analysis/rational-numbers/
		*
		*    n1/d1 = (n2/d2) * q + r, where 0 ≤ r < n2/d2
		* => d2 * n1 = n2 * d1 * q + d1 * d2 * r
		* => r = (d2 * n1 - n2 * d1 * q) / (d1 * d2)
		*      = (d2 * n1 - n2 * d1 * floor((d2 * n1) / (n2 * d1))) / (d1 * d2)
		*      = ((d2 * n1) % (n2 * d1)) / (d1 * d2)
		*/
		return newFraction(this["s"] * (P$1["d"] * this["n"]) % (P$1["n"] * this["d"]), P$1["d"] * this["d"]);
	},
	/**
	* Calculates the fractional gcd of two rational numbers
	*
	* Ex: new Fraction(5,8).gcd(3,7) => 1/56
	*/
	"gcd": function(a, b) {
		parse(a, b);
		return newFraction(gcd(P$1["n"], this["n"]) * gcd(P$1["d"], this["d"]), P$1["d"] * this["d"]);
	},
	/**
	* Calculates the fractional lcm of two rational numbers
	*
	* Ex: new Fraction(5,8).lcm(3,7) => 15
	*/
	"lcm": function(a, b) {
		parse(a, b);
		if (P$1["n"] === C_ZERO && this["n"] === C_ZERO) return newFraction(C_ZERO, C_ONE);
		return newFraction(P$1["n"] * this["n"], gcd(P$1["n"], this["n"]) * gcd(P$1["d"], this["d"]));
	},
	/**
	* Gets the inverse of the fraction, means numerator and denominator are exchanged
	*
	* Ex: new Fraction([-3, 4]).inverse() => -4 / 3
	**/
	"inverse": function() {
		return newFraction(this["s"] * this["d"], this["n"]);
	},
	/**
	* Calculates the fraction to some integer exponent
	*
	* Ex: new Fraction(-1,2).pow(-3) => -8
	*/
	"pow": function(a, b) {
		parse(a, b);
		if (P$1["d"] === C_ONE) {
			if (P$1["s"] < C_ZERO) return newFraction((this["s"] * this["d"]) ** P$1["n"], this["n"] ** P$1["n"]);
			else return newFraction((this["s"] * this["n"]) ** P$1["n"], this["d"] ** P$1["n"]);
		}
		if (this["s"] < C_ZERO) return null;
		let N = factorize(this["n"]);
		let D = factorize(this["d"]);
		let n = C_ONE;
		let d = C_ONE;
		for (let k in N) {
			if (k === "1") continue;
			if (k === "0") {
				n = C_ZERO;
				break;
			}
			N[k] *= P$1["n"];
			if (N[k] % P$1["d"] === C_ZERO) N[k] /= P$1["d"];
			else return null;
			n *= BigInt(k) ** N[k];
		}
		for (let k in D) {
			if (k === "1") continue;
			D[k] *= P$1["n"];
			if (D[k] % P$1["d"] === C_ZERO) D[k] /= P$1["d"];
			else return null;
			d *= BigInt(k) ** D[k];
		}
		if (P$1["s"] < C_ZERO) return newFraction(d, n);
		return newFraction(n, d);
	},
	/**
	* Calculates the logarithm of a fraction to a given rational base
	*
	* Ex: new Fraction(27, 8).log(9, 4) => 3/2
	*/
	"log": function(a, b) {
		parse(a, b);
		if (this["s"] <= C_ZERO || P$1["s"] <= C_ZERO) return null;
		const allPrimes = Object.create(null);
		const baseFactors = factorize(P$1["n"]);
		const T1 = factorize(P$1["d"]);
		const numberFactors = factorize(this["n"]);
		const T2 = factorize(this["d"]);
		for (const prime in T1) baseFactors[prime] = (baseFactors[prime] || C_ZERO) - T1[prime];
		for (const prime in T2) numberFactors[prime] = (numberFactors[prime] || C_ZERO) - T2[prime];
		for (const prime in baseFactors) {
			if (prime === "1") continue;
			allPrimes[prime] = true;
		}
		for (const prime in numberFactors) {
			if (prime === "1") continue;
			allPrimes[prime] = true;
		}
		let retN = null;
		let retD = null;
		for (const prime in allPrimes) {
			const baseExponent = baseFactors[prime] || C_ZERO;
			const numberExponent = numberFactors[prime] || C_ZERO;
			if (baseExponent === C_ZERO) {
				if (numberExponent !== C_ZERO) return null;
				continue;
			}
			let curN = numberExponent;
			let curD = baseExponent;
			const gcdValue = gcd(curN, curD);
			curN /= gcdValue;
			curD /= gcdValue;
			if (retN === null && retD === null) {
				retN = curN;
				retD = curD;
			} else if (curN * retD !== retN * curD) return null;
		}
		return retN !== null && retD !== null ? newFraction(retN, retD) : null;
	},
	/**
	* Check if two rational numbers are the same
	*
	* Ex: new Fraction(19.6).equals([98, 5]);
	**/
	"equals": function(a, b) {
		parse(a, b);
		return this["s"] * this["n"] * P$1["d"] === P$1["s"] * P$1["n"] * this["d"];
	},
	/**
	* Check if this rational number is less than another
	*
	* Ex: new Fraction(19.6).lt([98, 5]);
	**/
	"lt": function(a, b) {
		parse(a, b);
		return this["s"] * this["n"] * P$1["d"] < P$1["s"] * P$1["n"] * this["d"];
	},
	/**
	* Check if this rational number is less than or equal another
	*
	* Ex: new Fraction(19.6).lt([98, 5]);
	**/
	"lte": function(a, b) {
		parse(a, b);
		return this["s"] * this["n"] * P$1["d"] <= P$1["s"] * P$1["n"] * this["d"];
	},
	/**
	* Check if this rational number is greater than another
	*
	* Ex: new Fraction(19.6).lt([98, 5]);
	**/
	"gt": function(a, b) {
		parse(a, b);
		return this["s"] * this["n"] * P$1["d"] > P$1["s"] * P$1["n"] * this["d"];
	},
	/**
	* Check if this rational number is greater than or equal another
	*
	* Ex: new Fraction(19.6).lt([98, 5]);
	**/
	"gte": function(a, b) {
		parse(a, b);
		return this["s"] * this["n"] * P$1["d"] >= P$1["s"] * P$1["n"] * this["d"];
	},
	/**
	* Compare two rational numbers
	* < 0 iff this < that
	* > 0 iff this > that
	* = 0 iff this = that
	*
	* Ex: new Fraction(19.6).compare([98, 5]);
	**/
	"compare": function(a, b) {
		parse(a, b);
		let t = this["s"] * this["n"] * P$1["d"] - P$1["s"] * P$1["n"] * this["d"];
		return (C_ZERO < t) - (t < C_ZERO);
	},
	/**
	* Calculates the ceil of a rational number
	*
	* Ex: new Fraction('4.(3)').ceil() => (5 / 1)
	**/
	"ceil": function(places) {
		places = C_TEN ** BigInt(places || 0);
		return newFraction(ifloor(this["s"] * places * this["n"] / this["d"]) + (places * this["n"] % this["d"] > C_ZERO && this["s"] >= C_ZERO ? C_ONE : C_ZERO), places);
	},
	/**
	* Calculates the floor of a rational number
	*
	* Ex: new Fraction('4.(3)').floor() => (4 / 1)
	**/
	"floor": function(places) {
		places = C_TEN ** BigInt(places || 0);
		return newFraction(ifloor(this["s"] * places * this["n"] / this["d"]) - (places * this["n"] % this["d"] > C_ZERO && this["s"] < C_ZERO ? C_ONE : C_ZERO), places);
	},
	/**
	* Rounds a rational numbers
	*
	* Ex: new Fraction('4.(3)').round() => (4 / 1)
	**/
	"round": function(places) {
		places = C_TEN ** BigInt(places || 0);
		return newFraction(ifloor(this["s"] * places * this["n"] / this["d"]) + this["s"] * ((this["s"] >= C_ZERO ? C_ONE : C_ZERO) + C_TWO * (places * this["n"] % this["d"]) > this["d"] ? C_ONE : C_ZERO), places);
	},
	/**
	* Rounds a rational number to a multiple of another rational number
	*
	* Ex: new Fraction('0.9').roundTo("1/8") => 7 / 8
	**/
	"roundTo": function(a, b) {
		parse(a, b);
		const n = this["n"] * P$1["d"];
		const d = this["d"] * P$1["n"];
		const r = n % d;
		let k = ifloor(n / d);
		if (r + r >= d) k++;
		return newFraction(this["s"] * k * P$1["n"], P$1["d"]);
	},
	/**
	* Check if two rational numbers are divisible
	*
	* Ex: new Fraction(19.6).divisible(1.5);
	*/
	"divisible": function(a, b) {
		parse(a, b);
		if (P$1["n"] === C_ZERO) return false;
		return this["n"] * P$1["d"] % (P$1["n"] * this["d"]) === C_ZERO;
	},
	/**
	* Returns a decimal representation of the fraction
	*
	* Ex: new Fraction("100.'91823'").valueOf() => 100.91823918239183
	**/
	"valueOf": function() {
		return Number(this["s"] * this["n"]) / Number(this["d"]);
	},
	/**
	* Creates a string representation of a fraction with all digits
	*
	* Ex: new Fraction("100.'91823'").toString() => "100.(91823)"
	**/
	"toString": function(dec = 15) {
		let N = this["n"];
		let D = this["d"];
		let cycLen = cycleLen(N, D);
		let cycOff = cycleStart(N, D, cycLen);
		let str = this["s"] < C_ZERO ? "-" : "";
		str += ifloor(N / D);
		N %= D;
		N *= C_TEN;
		if (N) str += ".";
		if (cycLen) {
			for (let i = cycOff; i--;) {
				str += ifloor(N / D);
				N %= D;
				N *= C_TEN;
			}
			str += "(";
			for (let i = cycLen; i--;) {
				str += ifloor(N / D);
				N %= D;
				N *= C_TEN;
			}
			str += ")";
		} else for (let i = dec; N && i--;) {
			str += ifloor(N / D);
			N %= D;
			N *= C_TEN;
		}
		return str;
	},
	/**
	* Returns a string-fraction representation of a Fraction object
	*
	* Ex: new Fraction("1.'3'").toFraction() => "4 1/3"
	**/
	"toFraction": function(showMixed = false) {
		let n = this["n"];
		let d = this["d"];
		let str = this["s"] < C_ZERO ? "-" : "";
		if (d === C_ONE) str += n;
		else {
			const whole = ifloor(n / d);
			if (showMixed && whole > C_ZERO) {
				str += whole;
				str += " ";
				n %= d;
			}
			str += n;
			str += "/";
			str += d;
		}
		return str;
	},
	/**
	* Returns a latex representation of a Fraction object
	*
	* Ex: new Fraction("1.'3'").toLatex() => "\frac{4}{3}"
	**/
	"toLatex": function(showMixed = false) {
		let n = this["n"];
		let d = this["d"];
		let str = this["s"] < C_ZERO ? "-" : "";
		if (d === C_ONE) str += n;
		else {
			const whole = ifloor(n / d);
			if (showMixed && whole > C_ZERO) {
				str += whole;
				n %= d;
			}
			str += "\\frac{";
			str += n;
			str += "}{";
			str += d;
			str += "}";
		}
		return str;
	},
	/**
	* Returns an array of continued fraction elements
	*
	* Ex: new Fraction("7/8").toContinued() => [0,1,7]
	*/
	"toContinued": function() {
		let a = this["n"];
		let b = this["d"];
		const res = [];
		while (b) {
			res.push(ifloor(a / b));
			const t = a % b;
			a = b;
			b = t;
		}
		return res;
	},
	"simplify": function(eps = .001) {
		const ieps = BigInt(Math.ceil(1 / eps));
		const thisABS = this["abs"]();
		const cont = thisABS["toContinued"]();
		for (let i = 1; i < cont.length; i++) {
			let s = newFraction(cont[i - 1], C_ONE);
			for (let k = i - 2; k >= 0; k--) s = s["inverse"]()["add"](cont[k]);
			let t = s["sub"](thisABS);
			if (t["n"] * ieps < t["d"]) return s["mul"](this["s"]);
		}
		return this;
	}
};
const abs = (x) => x < 0n ? -x : x;
const MADE = /* @__PURE__ */ new WeakSet();
/** fraction.js の値（約分済み・分母は正・符号は s）を、Tally の有理数にする。 */
function back(f) {
	const r = Object.freeze({
		n: f.s * f.n,
		d: f.d
	});
	MADE.add(r);
	return r;
}
const fr = (a) => new Fraction(made(a).n, a.d);
/** 分母を正、約分した形にする（同じ数は同じ形：比べるときに形を合わせない）。 */
function rational(n, d = 1n) {
	if (typeof n !== "bigint" || typeof d !== "bigint") throw new RangeError("有理数の分子・分母は整数（bigint）");
	if (d === 0n) throw new RangeError("0 で割れない");
	return back(new Fraction(n, d));
}
/** q か rational で作った有理数か（約分済み・分母が正）を確かめる。 */
function made(a) {
	if (!MADE.has(a)) throw new RangeError("有理数は q か rational で作る（形を確かめていない値は使わない）");
	return a;
}
const MAX_EXP = 1e3;
/** 10 進の表記の有効数字の桁数（"0.00120" → 3、"1.5e-7" → 2）。 */
function significantDigits(s) {
	return s.replace(/^[+-]/, "").split(/e/i)[0].replace(".", "").replace(/^0+/, "").replace(/0+$/, "").length;
}
const DECIMAL = /^([+-])?(\d+)(?:\.(\d+))?(?:e([+-]?\d+))?$/i;
/** 10 進の数を有理数にする。number は最短の 10 進表記で読む（0.1 → 1/10）。 */
function q(x) {
	if (typeof x === "object") {
		if (x === null || typeof x.n !== "bigint" || typeof x.d !== "bigint") throw new RangeError("有理数の形（n・d が整数）でない");
		return rational(x.n, x.d);
	}
	if (typeof x === "bigint") return rational(x);
	if (typeof x === "number") {
		if (!Number.isFinite(x)) throw new RangeError(`有限の数でない：${x}`);
		if (!Number.isSafeInteger(x) && significantDigits(String(x)) > 15) throw new RangeError(`浮動小数の計算結果かもしれない数（有効数字 16 桁以上）は読まない。データは文字列で渡す：${x}`);
	}
	const s = String(x).trim();
	const m = DECIMAL.exec(s);
	if (!m) throw new RangeError(`10 進の数として読めない：「${s}」`);
	const [, sign, int, frac = "", exp = "0"] = m;
	let n = BigInt(int + frac);
	let d = 10n ** BigInt(frac.length);
	const e = Number(exp);
	if (Math.abs(e) > MAX_EXP) throw new RangeError(`指数が大きすぎる（±${MAX_EXP} まで）：「${s}」`);
	if (e > 0) n *= 10n ** BigInt(e);
	if (e < 0) d *= 10n ** BigInt(-e);
	return rational(sign === "-" ? -n : n, d);
}
const ZERO = rational(0n);
const ONE = rational(1n);
const add = (a, b) => back(fr(a).add(fr(b)));
const sub = (a, b) => back(fr(a).sub(fr(b)));
const mul = (a, b) => back(fr(a).mul(fr(b)));
function div(a, b) {
	made(a);
	made(b);
	if (b.n === 0n) throw new RangeError("0 で割れない");
	return back(fr(a).div(fr(b)));
}
/** a と b の大小：負なら a＜b、0 なら等しい、正なら a＞b。 */
const cmp = (a, b) => Math.sign(Number(fr(a).compare(fr(b))));
const eq = (a, b) => (made(a), made(b), a.n === b.n && a.d === b.d);
const sign = (a) => (made(a), a.n < 0n ? -1 : a.n > 0n ? 1 : 0);
/** 整数の累乗（指数は整数。負なら逆数）。 */
function pow(a, k) {
	made(a);
	if (!Number.isInteger(k)) throw new RangeError(`累乗の指数は整数：${k}`);
	if (k < 0) return div(ONE, pow(a, -k));
	return back(fr(a).pow(k));
}
/** "分子/分母" の形（独立な見本と照らすとき・記録に残すとき）。整数は分母を書かない。 */
const toFraction = (a) => (made(a), a.d === 1n ? `${a.n}` : `${a.n}/${a.d}`);
/**
* 画面・図に渡す浮動小数：最も近い number（偶数への丸め。IEEE 754 の読みと同じ）。0 に近すぎれば 0。
* number で表せない大きさ（約 1.8×10^308 以上）は、無限大を返さずに止める。
* 2 進で直接求める（10 進の途中の桁で切ってから読むと、最も近い number にならないことがある。外部レビュー T-19）。
*/
function toNumber(a) {
	made(a);
	if (a.n === 0n) return 0;
	const neg = a.n < 0n;
	const N = abs(a.n);
	const D = a.d;
	const bits = (x) => x.toString(2).length;
	let e = bits(N) - bits(D) - 53;
	for (;;) {
		if (e < -1074) e = -1074;
		const num = e >= 0 ? N : N << BigInt(-e);
		const den = e >= 0 ? D << BigInt(e) : D;
		let m = num / den;
		if (m >= 1n << 53n) {
			e += 1;
			continue;
		}
		if (m < 1n << 52n && e > -1074) {
			e -= 1;
			continue;
		}
		const rem2 = num % den * 2n;
		if (rem2 > den || rem2 === den && m % 2n === 1n) m += 1n;
		if (m === 1n << 53n) {
			m = 1n << 52n;
			e += 1;
		}
		if (e + 53 > 1024) throw new RangeError("number で表せない大きさ（約 1.8×10^308 以上）");
		const v = Number(m) * 2 ** e;
		return neg ? -v : v;
	}
}
const exact = (value) => ({
	kind: "exact",
	value: made(value)
});
/** 近い値（真の値が lo 以上 hi 以下）。lo＞hi は止める。 */
function approx(lo, hi) {
	made(lo);
	made(hi);
	if (cmp(lo, hi) > 0) throw new RangeError("近い値の区間は 下の端 ≦ 上の端");
	return {
		kind: "approx",
		lo,
		hi
	};
}
/** 整数の n 乗根の切り捨て（x≧0）。ニュートン法を整数で行う。 */
function iroot(x, n) {
	if (!Number.isInteger(n) || n < 1) throw new RangeError(`根の次数は 1 以上の整数：${n}`);
	if (x < 0n) throw new RangeError("負の数の根は取らない");
	if (x < 2n) return x;
	const N = BigInt(n);
	let r = 1n << BigInt(Math.ceil(x.toString(2).length / n));
	for (;;) {
		const next = ((N - 1n) * r + x / r ** (N - 1n)) / N;
		if (next >= r) break;
		r = next;
	}
	while (r ** N > x) r -= 1n;
	while ((r + 1n) ** N <= x) r += 1n;
	return r;
}
/** 有理数 a（≧0）の n 乗根。ちょうど n 乗の有理数なら有理数のまま返す。 */
function root(a, n) {
	made(a);
	if (!Number.isInteger(n) || n < 1) throw new RangeError(`根の次数は 1 以上の整数：${n}`);
	if (a.n < 0n) throw new RangeError("負の数の根は取らない（実数の範囲で決まらない）");
	if (n === 1) return exact(a);
	const rn = iroot(a.n, n);
	const rd = iroot(a.d, n);
	const N = BigInt(n);
	if (rn ** N === a.n && rd ** N === a.d) return exact(rational(rn, rd));
	return {
		kind: "root",
		sign: 1,
		radicand: a,
		n
	};
}
const sqrt = (a) => root(a, 2);
/**
* 10^-digits 単位で切り捨てた値（0 に向かって）と、切り捨てで端数が残ったか。丸め（format.ts）はこれだけを使う。
* root のとき：|x|・10^digits の整数部分は iroot(radicand・10^(n・digits)) で正確に出る。
*/
function truncateAt(x, digits) {
	if (!Number.isInteger(digits) || digits < 0) throw new RangeError(`桁は 0 以上の整数：${digits}`);
	const scale = 10n ** BigInt(digits);
	if (x.kind === "approx") {
		const a = truncateAt(exact(x.lo), digits), b = truncateAt(exact(x.hi), digits);
		if (a.int !== b.int || a.sign !== b.sign) throw new RangeError("近い値の幅が桁の境目をまたぐので決められない（精度を上げるか、桁を減らす）");
		return {
			int: a.int,
			inexact: true,
			sign: a.sign
		};
	}
	if (x.kind === "exact") {
		const v = x.value;
		const s = v.n < 0n ? -1 : v.n > 0n ? 1 : 0;
		const num = (v.n < 0n ? -v.n : v.n) * scale;
		return {
			int: num / v.d,
			inexact: num % v.d !== 0n,
			sign: s
		};
	}
	const { radicand: a, n } = x;
	const N = BigInt(n);
	const s10 = 10n ** (BigInt(digits) * N);
	const inner = a.n * s10 / a.d;
	if (a.n < 0n) throw new RangeError("負の数の根は取らない");
	const int = iroot(inner, n);
	return {
		int,
		inexact: int ** N * a.d !== a.n * s10,
		sign: a.n === 0n ? 0 : x.sign
	};
}
/**
* 画面・図に渡す浮動小数（相対誤差は number の精度いっぱい）。根は、根の値が有効数字 24 桁になる桁まで切り捨てた有理数を
* toNumber で読む（根の中身を先に number にすると、中身が 10^±308 を出たとき、根の値が範囲内でも 0 や無限大になる）。
*/
function realToNumber(x) {
	if (x.kind === "exact") return toNumber(x.value);
	if (x.kind === "approx") return toNumber(rational(x.lo.n * x.hi.d + x.hi.n * x.lo.d, 2n * x.lo.d * x.hi.d));
	const { radicand: a, n } = x;
	if (a.n === 0n) return 0;
	const mag = Math.floor((a.n.toString().length - a.d.toString().length) / n);
	const digits = Math.max(0, 24 - mag);
	const t = truncateAt(x, digits);
	return x.sign * toNumber(rational(t.int, 10n ** BigInt(digits)));
}
/** 有理数どうしの大小と同じ意味で、Value を有理数と比べる（境目の判定などに使う）。 */
function compareToRational(x, b) {
	if (x.kind === "exact") return cmp(x.value, b);
	if (x.kind === "approx") {
		if (cmp(x.hi, b) < 0) return -1;
		if (cmp(x.lo, b) > 0) return 1;
		if (cmp(x.lo, b) === 0 && cmp(x.hi, b) === 0) return 0;
		throw new RangeError("近い値の区間が比べる数をまたぐので、大小を決められない");
	}
	if (x.sign < 0) return -compareToRational({
		...x,
		sign: 1
	}, rational(-b.n, b.d));
	if (b.n < 0n) return 1;
	const N = BigInt(x.n);
	return cmp(x.radicand, rational(b.n ** N, b.d ** N));
}
const absQ = (c) => c.n < 0n ? rational(-c.n, c.d) : c;
function rootOf(sign, radicand, n) {
	if (radicand.n === 0n) return exact(rational(0n));
	const r = root(radicand, n);
	if (r.kind === "exact") return exact(sign < 0 ? rational(-r.value.n, r.value.d) : r.value);
	if (r.kind !== "root") throw new RangeError("根にならない");
	return {
		kind: "root",
		sign: sign < 0 ? -1 : 1,
		radicand: r.radicand,
		n: r.n
	};
}
/** 値どうしの掛け算（exact・root。根どうしは次数が同じときだけ。近い値はまだ）。 */
function mulV(a, b) {
	if (a.kind === "exact" && b.kind === "exact") return exact(mul(a.value, b.value));
	if (a.kind === "root" && b.kind === "exact") return mulV(b, a);
	if (a.kind === "exact" && b.kind === "root") {
		const c = a.value;
		if (c.n === 0n) return exact(rational(0n));
		const cn = pow(absQ(c), b.n);
		return rootOf((c.n < 0n ? -1 : 1) * b.sign, mul(b.radicand, cn), b.n);
	}
	if (a.kind === "root" && b.kind === "root" && a.n === b.n) return rootOf(a.sign * b.sign, mul(a.radicand, b.radicand), a.n);
	throw new RangeError("この値の組の掛け算はまだできない（次数の違う根・近い値）");
}
/** 値どうしの割り算（0 で割るのは止める）。 */
function divV(a, b) {
	if (b.kind === "exact") {
		if (b.value.n === 0n) throw new RangeError("0 で割れない");
		return mulV(a, exact(div(rational(1n), b.value)));
	}
	if (b.kind === "root") return mulV(a, rootOf(b.sign, div(rational(1n), b.radicand), b.n));
	throw new RangeError("この値の組の割り算はまだできない（近い値）");
}
const DIGITS = 40;
/** 値を、真の値を含む区間 [lo, hi] にする（ちょうどの数は幅 0）。 */
function toInterval(x) {
	if (x.kind === "exact") return {
		lo: x.value,
		hi: x.value
	};
	if (x.kind === "approx") return {
		lo: x.lo,
		hi: x.hi
	};
	const t = truncateAt(x, DIGITS);
	const s10 = 10n ** BigInt(DIGITS);
	const a = rational(BigInt(t.sign) * t.int, s10);
	if (!t.inexact) return {
		lo: a,
		hi: a
	};
	const b = rational(BigInt(t.sign) * (t.int + 1n), s10);
	return t.sign < 0 ? {
		lo: b,
		hi: a
	} : {
		lo: a,
		hi: b
	};
}
/** 値どうしの足し算（根が混ざれば近い値） */
function addV(a, b) {
	if (a.kind === "exact" && b.kind === "exact") return exact(add(a.value, b.value));
	const x = toInterval(a), y = toInterval(b);
	return approx(add(x.lo, y.lo), add(x.hi, y.hi));
}
/** 値どうしの引き算（根が混ざれば近い値） */
function subV(a, b) {
	if (a.kind === "exact" && b.kind === "exact") return exact(sub(a.value, b.value));
	const x = toInterval(a), y = toInterval(b);
	return approx(sub(x.lo, y.hi), sub(x.hi, y.lo));
}
const all = (xs) => {
	if (!Array.isArray(xs)) throw new RangeError("データは並び（配列）で渡す");
	return xs.map(q);
};
function need(xs, n, what) {
	if (!Array.isArray(xs)) throw new RangeError("データは並び（配列）で渡す");
	if (xs.length < n) throw new RangeError(`${what}は ${n} 個以上のデータで決まる（今 ${xs.length} 個）`);
}
/** 足し算（2 つ以上でもよい） */
function plus(...xs) {
	return all(xs).reduce(add, ZERO);
}
/** 引き算 a − b */
const minus = (a, b) => sub(q(a), q(b));
/** 掛け算（2 つ以上でもよい） */
function times(...xs) {
	return all(xs).reduce(mul, ONE);
}
/** 割り算 a ÷ b（b＝0 は止める） */
const over = (a, b) => div(q(a), q(b));
/** 合計 Σx */
function sum(xs) {
	return all(xs).reduce(add, ZERO);
}
/** 平均 x̄＝Σx÷n */
function mean(xs) {
	need(xs, 1, "平均");
	return div(sum(xs), rational(BigInt(xs.length)));
}
/** 重み付き平均 Σwx÷Σw（重みは 0 以上、合計は正） */
function weightedMean(xs, ws) {
	need(xs, 1, "重み付き平均");
	if (xs.length !== ws.length) throw new RangeError(`値と重みの数が違う（値 ${xs.length}・重み ${ws.length}）`);
	const w = all(ws);
	if (w.some((v) => v.n < 0n)) throw new RangeError("重みは 0 以上");
	const tw = w.reduce(add, ZERO);
	if (tw.n === 0n) throw new RangeError("重みの合計が 0 なので決まらない");
	return div(all(xs).reduce((s, x, i) => add(s, mul(x, w[i])), ZERO), tw);
}
const sorted = (xs) => [...xs].sort(cmp);
const midOfSorted = (s) => {
	const n = s.length;
	return n % 2 ? s[(n - 1) / 2] : div(add(s[n / 2 - 1], s[n / 2]), rational(2n));
};
/** 中央値 */
function median(xs) {
	need(xs, 1, "中央値");
	return midOfSorted(sorted(all(xs)));
}
/** 四分位数（半分ずつの中央値）。n≧2 */
function quartiles(xs) {
	need(xs, 2, "四分位数");
	const s = sorted(all(xs)), n = s.length, h = Math.floor(n / 2);
	return {
		q1: midOfSorted(s.slice(0, h)),
		q2: midOfSorted(s),
		q3: midOfSorted(s.slice(n - h))
	};
}
/**
* p 分位点（決め方：1＋p(n−1) 番目を、前後の値で直線に補間する）。0≦p≦1。
* 同じ決め方の道具：Excel の QUARTILE.INC・PERCENTILE.INC、R の quantile（type 7。既定）、NumPy の percentile（既定の linear）、
* Python の statistics.quantiles(method="inclusive")（登録簿の tools。Python の statistics とは見本の生成で照らす）。
* 四分位数（quartiles：半分ずつの中央値）とは別の決め方で、同じデータでも値が違うことがある。
*/
function quantile(xs, p) {
	need(xs, 1, "分位点");
	const pp = q(p);
	if (cmp(pp, ZERO) < 0 || cmp(pp, ONE) > 0) throw new RangeError("分位点の p は 0 以上 1 以下");
	const s = sorted(all(xs));
	const h = mul(pp, rational(BigInt(s.length - 1)));
	const k = h.n / h.d;
	const f = sub(h, rational(k));
	const lo = s[Number(k)];
	if (f.n === 0n) return lo;
	return add(lo, mul(f, sub(s[Number(k) + 1], lo)));
}
/** 最頻値（いちばん多く出る値。並ぶときは全部を小さい順に返す） */
function modes(xs) {
	need(xs, 1, "最頻値");
	const count = /* @__PURE__ */ new Map();
	for (const v of all(xs)) {
		const k = `${v.n}/${v.d}`;
		const e = count.get(k);
		if (e) e.c++;
		else count.set(k, {
			v,
			c: 1
		});
	}
	const top = Math.max(...[...count.values()].map((e) => e.c));
	return sorted([...count.values()].filter((e) => e.c === top).map((e) => e.v));
}
/** 範囲（最大−最小） */
function range(xs) {
	need(xs, 1, "範囲");
	const s = sorted(all(xs));
	return sub(s[s.length - 1], s[0]);
}
/** 偏差平方和 Σ(x−x̄)² */
function sumSq(xs) {
	need(xs, 1, "偏差平方和");
	const m = mean(xs);
	return all(xs).reduce((s, x) => add(s, pow(sub(x, m), 2)), ZERO);
}
/** データの分散（n で割る） */
function dataVar(xs) {
	need(xs, 1, "データの分散");
	return div(sumSq(xs), rational(BigInt(xs.length)));
}
/** 不偏分散（n−1 で割る）。n≧2 */
function unbiasedVar(xs) {
	need(xs, 2, "不偏分散");
	return div(sumSq(xs), rational(BigInt(xs.length - 1)));
}
/** データの標準偏差（データの分散の平方根） */
const dataSd = (xs) => sqrt(dataVar(xs));
/** 不偏分散の平方根 s */
const sampleSd = (xs) => sqrt(unbiasedVar(xs));
/** 変動係数 s÷x̄（s は不偏分散の平方根）。平均が正のときだけ */
function cv(xs) {
	const m = mean(xs);
	if (m.n <= 0n) throw new RangeError("変動係数は平均が正のときだけ決まる");
	return sqrt(div(unbiasedVar(xs), pow(m, 2)));
}
/** 幾何平均 (Πx)^(1/n)。値はすべて正 */
function geometricMean(xs) {
	need(xs, 1, "幾何平均");
	const v = all(xs);
	if (v.some((x) => x.n <= 0n)) throw new RangeError("幾何平均は値がすべて正のときだけ決まる");
	return root(v.reduce(mul, ONE), v.length);
}
/** 調和平均 n÷Σ(1/x)。値はすべて正 */
function harmonicMean(xs) {
	need(xs, 1, "調和平均");
	const v = all(xs);
	if (v.some((x) => x.n <= 0n)) throw new RangeError("調和平均は値がすべて正のときだけ決まる");
	return div(rational(BigInt(v.length)), v.reduce((s, x) => add(s, div(ONE, x)), ZERO));
}
/** 個数 n */
function count(xs) {
	return rational(BigInt(all(xs).length));
}
/** 最大（空のデータは止める） */
function max(xs) {
	need(xs, 1, "最大");
	return sorted(all(xs))[xs.length - 1];
}
/** 最小（空のデータは止める） */
function min(xs) {
	need(xs, 1, "最小");
	return sorted(all(xs))[0];
}
/** 絶対値 */
const absolute = (x) => {
	const v = q(x);
	return v.n < 0n ? sub(ZERO, v) : v;
};
/** 切り捨て ⌊x⌋（その数以下の最大の整数） */
function floor(x) {
	const v = q(x);
	const t = v.n / v.d;
	return rational(v.n < 0n && t * v.d !== v.n ? t - 1n : t);
}
/** 切り上げ ⌈x⌉（その数以上の最小の整数） */
function ceil(x) {
	const v = q(x);
	const t = v.n / v.d;
	return rational(v.n > 0n && t * v.d !== v.n ? t + 1n : t);
}
/** 整数の商 ⌊a÷b⌋（b＝0 は止める。Python の // と同じ向き：負の無限大へ） */
const floorDiv = (a, b) => floor(div(q(a), q(b)));
/** 余り a − b·⌊a÷b⌋（b＝0 は止める。符号は b と同じ。Python の % と同じ） */
const mod = (a, b) => sub(q(a), mul(q(b), floorDiv(a, b)));
/** 積 Πx（空の積は 1） */
function product(xs) {
	return all(xs).reduce(mul, ONE);
}
/** 各要素に k を足した並び */
function addEach(xs, k) {
	const kk = q(k);
	return all(xs).map((x) => add(x, kk));
}
/** 各要素を k で割った並び（k＝0 は止める） */
function divEach(xs, k) {
	const kk = q(k);
	return all(xs).map((x) => div(x, kk));
}
/** 小さい順に並べ直した並び（同じ値はそのまま並べる） */
function sortAsc(xs) {
	return sorted(all(xs));
}
/** 累積和（前から足していった並び） */
function cumsum(xs) {
	let s = ZERO;
	return all(xs).map((x) => s = add(s, x));
}
/** i 番目（0 から数える。範囲の外は止める） */
function at(xs, i) {
	const v = all(xs);
	const k = q(i);
	if (k.d !== 1n || k.n < 0n || k.n >= BigInt(v.length)) throw new RangeError(`何番目かは 0 以上 ${v.length - 1} 以下の整数：${toFraction(k)}`);
	return v[Number(k.n)];
}
/**
* 階級に分けて数える（左を含み右を含まない：lo＋k·w 以上 lo＋(k＋1)·w 未満）。階級は lo から、いちばん大きい値を含む階級まで作る。
* w は正。lo より小さい値があれば止める（数えられない値を黙って落とさない）。
*/
function countBinsLeftClosed(xs, lo, w) {
	need(xs, 1, "階級の度数");
	const v = all(xs);
	const l = q(lo), ww = q(w);
	if (ww.n <= 0n) throw new RangeError("階級の幅は正");
	if (v.some((x) => cmp(x, l) < 0)) throw new RangeError("最初の階級の下の端より小さい値がある");
	const k = (x) => Number(floor(div(sub(x, l), ww)).n);
	const n = k(sorted(v)[v.length - 1]) + 1;
	const out = Array.from({ length: n }, () => 0n);
	for (const x of v) out[k(x)] += 1n;
	return out.map((c) => rational(c));
}
/**
* 度数の並びから、中央の位置（(n＋1)÷2 番目の切り捨てと切り上げ）が入る段階の番号（0 から）を 2 つ返す。
* 2 つが同じなら中央はその段階、違えば 2 つの段階の間。度数は 0 以上の整数で、合計は正。
*/
function countsMedianPositions(counts) {
	const c = all(counts);
	if (c.some((x) => x.d !== 1n || x.n < 0n)) throw new RangeError("度数は 0 以上の整数");
	const n = c.reduce((s, x) => s + x.n, 0n);
	if (n === 0n) throw new RangeError("度数の合計が 0");
	const pos = (r) => {
		let cum = 0n;
		for (let i = 0; i < c.length; i++) {
			cum += c[i].n;
			if (cum >= r) return rational(BigInt(i));
		}
		throw new RangeError("届かない");
	};
	return [pos((n + 1n) / 2n), pos((n + 2n) / 2n)];
}
/**
* 最頻値（どの値も 1 回ずつなら「無し」として空の並びを返す。並ぶときは全部を小さい順に）。
* modes（全部が 1 回ずつなら全部を返す）とは、全部が 1 回ずつのときの決め方だけが違う。教科書の代表値のラボはこちら。
*/
function modesRepeated(xs) {
	const v = all(xs);
	const m = modes(v);
	return v.filter((x) => cmp(x, m[0]) === 0).length < 2 ? [] : m;
}
/** 刈り込み平均：小さい順に並べ、両端から ⌊n·p⌋ 個ずつ除いた残りの平均（0≦p＜1/2） */
function trimmedMean(xs, p) {
	need(xs, 1, "刈り込み平均");
	const pp = q(p);
	if (cmp(pp, ZERO) < 0 || cmp(mul(pp, rational(2n)), ONE) >= 0) throw new RangeError("刈り込みの割合 p は 0 以上 1/2 未満");
	const s = sorted(all(xs));
	const k = Number(floor(mul(rational(BigInt(s.length)), pp)).n);
	return mean(s.slice(k, s.length - k));
}
/** a 以上 b 未満の個数（左を含み右を含まない） */
function countInRangeLeftClosed(xs, a, b) {
	const lo = q(a), hi = q(b);
	if (cmp(lo, hi) > 0) throw new RangeError("区間の下の端が上の端より大きい");
	return rational(BigInt(all(xs).filter((x) => cmp(x, lo) >= 0 && cmp(x, hi) < 0).length));
}
/** b 未満の個数 */
function countBelow(xs, b) {
	const hi = q(b);
	return rational(BigInt(all(xs).filter((x) => cmp(x, hi) < 0).length));
}
/** 各要素に k を掛けた並び */
function mulEach(xs, k) {
	const kk = q(k);
	return all(xs).map((x) => mul(x, kk));
}
const toReal = (x) => typeof x === "object" && "kind" in x ? x : exact(q(x));
/** 小数第 digits 位までに四捨五入する（digits は 0〜20 の整数）。 */
function roundHalfUp(x, digits) {
	if (!Number.isInteger(digits) || digits < 0 || digits > 20) throw new RangeError(`丸める桁は 0〜20 の整数：${digits}`);
	const t = truncateAt(toReal(x), digits + 1);
	let int = t.int / 10n;
	const last = t.int % 10n;
	if (last >= 5n) int += 1n;
	const approx = last !== 0n || t.inexact;
	const negative = t.sign < 0 && int !== 0n;
	return {
		value: rational(negative ? -int : int, 10n ** BigInt(digits)),
		approx,
		digits,
		scaled: int,
		negative
	};
}
var core_exports = /* @__PURE__ */ __exportAll({
	ONE: () => ONE,
	ZERO: () => ZERO,
	absolute: () => absolute,
	add: () => add,
	addEach: () => addEach,
	addV: () => addV,
	approx: () => approx,
	at: () => at,
	ceil: () => ceil,
	cmp: () => cmp,
	compareToRational: () => compareToRational,
	count: () => count,
	countBelow: () => countBelow,
	countBinsLeftClosed: () => countBinsLeftClosed,
	countInRangeLeftClosed: () => countInRangeLeftClosed,
	countsMedianPositions: () => countsMedianPositions,
	cumsum: () => cumsum,
	cv: () => cv,
	dataSd: () => dataSd,
	dataVar: () => dataVar,
	div: () => div,
	divEach: () => divEach,
	divV: () => divV,
	eq: () => eq,
	exact: () => exact,
	floor: () => floor,
	floorDiv: () => floorDiv,
	geometricMean: () => geometricMean,
	harmonicMean: () => harmonicMean,
	iroot: () => iroot,
	made: () => made,
	max: () => max,
	mean: () => mean,
	median: () => median,
	min: () => min,
	minus: () => minus,
	mod: () => mod,
	modes: () => modes,
	modesRepeated: () => modesRepeated,
	mul: () => mul,
	mulEach: () => mulEach,
	mulV: () => mulV,
	over: () => over,
	plus: () => plus,
	pow: () => pow,
	product: () => product,
	q: () => q,
	quantile: () => quantile,
	quartiles: () => quartiles,
	range: () => range,
	rational: () => rational,
	realToNumber: () => realToNumber,
	root: () => root,
	roundHalfUp: () => roundHalfUp,
	sampleSd: () => sampleSd,
	sign: () => sign,
	sortAsc: () => sortAsc,
	sqrt: () => sqrt,
	sub: () => sub,
	subV: () => subV,
	sum: () => sum,
	sumSq: () => sumSq,
	times: () => times,
	toFraction: () => toFraction,
	toInterval: () => toInterval,
	toNumber: () => toNumber,
	trimmedMean: () => trimmedMean,
	truncateAt: () => truncateAt,
	unbiasedVar: () => unbiasedVar,
	weightedMean: () => weightedMean
});
/** 小数第 digits 位までの書き方（四捨五入は計算エンジン）。 */
function fixed(x, digits) {
	const r = roundHalfUp(x, digits);
	const abs = r.scaled.toString().padStart(digits + 1, "0");
	const body = digits ? `${abs.slice(0, -digits)}.${abs.slice(-digits)}` : abs;
	return {
		text: `${r.negative ? "-" : ""}${body}`,
		approx: r.approx,
		value: r.value
	};
}
/** 表示の文字列。丸めで値が変わったときだけ mark（既定「≈」）を前に付ける。 */
function number(x, digits, mark = "≈") {
	const s = fixed(x, digits);
	return (s.approx ? mark : "") + s.text;
}
/**
* 並べて比べる数の桁をそろえる（2026-12-11。同じページに「27.6」と「27.60」が並ばないように）。
* それぞれの数がちょうど書ける最小の桁（0 から maxDigits まで）を求め、そのいちばん大きい桁で全部を書く。
* maxDigits までにちょうど書けない数があれば、桁は maxDigits になり、その数は丸めて approx が true になる。
*/
function aligned(xs, maxDigits) {
	if (!Number.isInteger(maxDigits) || maxDigits < 0 || maxDigits > 20) throw new RangeError(`桁の上限は 0〜20 の整数：${maxDigits}`);
	const need = (x) => {
		for (let d = 0; d <= maxDigits; d++) if (!roundHalfUp(x, d).approx) return d;
		return maxDigits;
	};
	const digits = xs.reduce((m, x) => need(x) > m ? need(x) : m, 0);
	return {
		digits,
		shown: xs.map((x) => fixed(x, digits))
	};
}
var present_exports = /* @__PURE__ */ __exportAll({
	aligned: () => aligned,
	fixed: () => fixed,
	number: () => number
});
const isList = (x) => Array.isArray(x);
function arity(args, n, name) {
	if (args.length !== n) throw new RangeError(`${name} は ${n} 個の値を取る（今 ${args.length} 個）`);
}
/** ちょうどの有理数として取り出す（根・近い値・並びは止める）。 */
function q1(x, name) {
	if (isList(x)) throw new RangeError(`${name} は数を取る（並びが来た）`);
	if (x.kind !== "exact") throw new RangeError(`${name} はちょうどの数を取る（${x.kind === "root" ? "根" : "近い値"}が来た）`);
	return x.value;
}
function list(x, name) {
	if (!isList(x)) throw new RangeError(`${name} は並び（データ）を取る`);
	return x.map((v) => q1(v, name));
}
function int(x, name) {
	const r = q1(x, name);
	if (r.d !== 1n || r.n > BigInt(Number.MAX_SAFE_INTEGER) || r.n < -BigInt(Number.MAX_SAFE_INTEGER)) throw new RangeError(`${name} は整数を取る`);
	return Number(r.n);
}
const E = (r) => exact(r);
const value = (x, name) => {
	if (isList(x)) throw new RangeError(`${name} は数を取る（並びが来た）`);
	return x;
};
const two = (promise, name, f) => ({
	promise,
	apply: (a) => (arity(a, 2, name), E(f(q1(a[0], name), q1(a[1], name))))
});
const one = (promise, name, f) => ({
	promise,
	apply: (a) => (arity(a, 1, name), E(f(q1(a[0], name))))
});
const data = (promise, name, f) => ({
	promise,
	apply: (a) => {
		arity(a, 1, name);
		const r = f(list(a[0], name));
		return "kind" in r ? r : E(r);
	}
});
/** 並びとちょうどの数 1 つを取り、並びを返す演算。 */
const listOut = (promise, name, f) => ({
	promise,
	apply: (a) => (arity(a, 2, name), f(list(a[0], name), q1(a[1], name)).map(E))
});
/** 大小：片方がちょうどの数なら、もう片方は根・近い値でもよい（近い値が境目をまたげば芯が止める）。 */
const compare = (name, f) => ({
	promise: "core.compareToRational",
	apply: (a) => {
		arity(a, 2, name);
		const x = value(a[0], name), y = value(a[1], name);
		let c;
		if (y.kind === "exact") c = compareToRational(x, y.value);
		else if (x.kind === "exact") c = -compareToRational(y, x.value);
		else throw new RangeError(`${name} は、片方がちょうどの数のときだけ比べる`);
		return E(q(f(c) ? 1 : 0));
	}
});
/** 演算が量をどう変えるか（骨格の量の確かめが使う）。無い演算（pow・floorDiv・mod）の結果は「分からない」。
* 率の合計・平均は止める（meanOf・sumOf）。重み付き平均・幾何平均は率にも使えるので止めない。 */
const QUANTITY = {
	"add": "same",
	"sub": "same",
	"mul": "mul",
	"div": "div",
	"neg": "keep",
	"sqrt": "sqrt",
	"abs": "keep",
	"floor": "keep",
	"ceil": "keep",
	"round": "keep",
	"sum": "sumOf",
	"count": "pure",
	"mean": "meanOf",
	"median": "keep",
	"max": "keep",
	"min": "keep",
	"range": "keep",
	"sumSq": "varOf",
	"dataVar": "varOf",
	"unbiasedVar": "varOf",
	"dataSd": "keep",
	"sampleSd": "keep",
	"cv": "pure",
	"geometricMean": "keep",
	"harmonicMean": "keep",
	"quantile": "keep",
	"weightedMean": "keep",
	"eq": "compare",
	"ne": "compare",
	"lt": "compare",
	"le": "compare",
	"gt": "compare",
	"ge": "compare"
};
const BASE = {
	add: {
		promise: "core.addV",
		apply: (a) => (arity(a, 2, "add"), addV(value(a[0], "add"), value(a[1], "add")))
	},
	sub: {
		promise: "core.subV",
		apply: (a) => (arity(a, 2, "sub"), subV(value(a[0], "sub"), value(a[1], "sub")))
	},
	mul: {
		promise: "core.mulV",
		apply: (a) => (arity(a, 2, "mul"), mulV(value(a[0], "mul"), value(a[1], "mul")))
	},
	div: {
		promise: "core.divV",
		apply: (a) => (arity(a, 2, "div"), divV(value(a[0], "div"), value(a[1], "div")))
	},
	neg: {
		promise: "core.mulV",
		apply: (a) => (arity(a, 1, "neg"), mulV(exact(q(-1)), value(a[0], "neg")))
	},
	pow: {
		promise: "core.pow",
		apply: (a) => (arity(a, 2, "pow"), E(pow(q1(a[0], "pow"), int(a[1], "pow の指数"))))
	},
	sqrt: {
		promise: "core.sqrt",
		apply: (a) => (arity(a, 1, "sqrt"), sqrt(q1(a[0], "sqrt")))
	},
	abs: one("core.absolute", "abs", absolute),
	floor: one("core.floor", "floor", floor),
	ceil: one("core.ceil", "ceil", ceil),
	floorDiv: two("core.floorDiv", "floorDiv", floorDiv),
	mod: two("core.mod", "mod", mod),
	round: {
		promise: "core.roundHalfUp",
		apply: (a) => (arity(a, 2, "round"), E(roundHalfUp(value(a[0], "round"), int(a[1], "round の桁")).value))
	},
	sum: data("core.sum", "sum", sum),
	count: data("core.count", "count", count),
	mean: data("core.mean", "mean", mean),
	median: data("core.median", "median", median),
	max: data("core.max", "max", max),
	min: data("core.min", "min", min),
	range: data("core.range", "range", range),
	sumSq: data("core.sumSq", "sumSq", sumSq),
	dataVar: data("core.dataVar", "dataVar", dataVar),
	unbiasedVar: data("core.unbiasedVar", "unbiasedVar", unbiasedVar),
	dataSd: data("core.dataSd", "dataSd", dataSd),
	sampleSd: data("core.sampleSd", "sampleSd", sampleSd),
	cv: data("core.cv", "cv", cv),
	geometricMean: data("core.geometricMean", "geometricMean", geometricMean),
	harmonicMean: data("core.harmonicMean", "harmonicMean", harmonicMean),
	quantile: {
		promise: "core.quantile",
		apply: (a) => (arity(a, 2, "quantile"), E(quantile(list(a[0], "quantile"), q1(a[1], "quantile の p"))))
	},
	weightedMean: {
		promise: "core.weightedMean",
		apply: (a) => (arity(a, 2, "weightedMean"), E(weightedMean(list(a[0], "weightedMean"), list(a[1], "weightedMean の重み"))))
	},
	product: data("core.product", "product", product),
	addEach: listOut("core.addEach", "addEach", (xs, k) => addEach(xs, k)),
	divEach: listOut("core.divEach", "divEach", (xs, k) => divEach(xs, k)),
	mulEach: listOut("core.mulEach", "mulEach", (xs, k) => mulEach(xs, k)),
	countInRange: {
		promise: "core.countInRangeLeftClosed",
		apply: (a) => (arity(a, 3, "countInRange"), E(countInRangeLeftClosed(list(a[0], "countInRange"), q1(a[1], "countInRange の下の端"), q1(a[2], "countInRange の上の端"))))
	},
	countBelow: {
		promise: "core.countBelow",
		apply: (a) => (arity(a, 2, "countBelow"), E(countBelow(list(a[0], "countBelow"), q1(a[1], "countBelow の端"))))
	},
	sort: {
		promise: "core.sortAsc",
		apply: (a) => (arity(a, 1, "sort"), sortAsc(list(a[0], "sort")).map(E))
	},
	cumsum: {
		promise: "core.cumsum",
		apply: (a) => (arity(a, 1, "cumsum"), cumsum(list(a[0], "cumsum")).map(E))
	},
	at: {
		promise: "core.at",
		apply: (a) => (arity(a, 2, "at"), E(at(list(a[0], "at"), q1(a[1], "at の番号"))))
	},
	countBins: {
		promise: "core.countBinsLeftClosed",
		apply: (a) => (arity(a, 3, "countBins"), countBinsLeftClosed(list(a[0], "countBins"), q1(a[1], "countBins の下の端"), q1(a[2], "countBins の幅")).map(E))
	},
	countsMedian: {
		promise: "core.countsMedianPositions",
		apply: (a) => (arity(a, 1, "countsMedian"), countsMedianPositions(list(a[0], "countsMedian")).map(E))
	},
	modes: {
		promise: "core.modes",
		apply: (a) => (arity(a, 1, "modes"), modes(list(a[0], "modes")).map(E))
	},
	modesRepeated: {
		promise: "core.modesRepeated",
		apply: (a) => (arity(a, 1, "modesRepeated"), modesRepeated(list(a[0], "modesRepeated")).map(E))
	},
	quartiles: {
		promise: "core.quartiles",
		apply: (a) => {
			arity(a, 1, "quartiles");
			const r = quartiles(list(a[0], "quartiles"));
			return [
				r.q1,
				r.q2,
				r.q3
			].map(E);
		}
	},
	trimmedMean: {
		promise: "core.trimmedMean",
		apply: (a) => (arity(a, 2, "trimmedMean"), E(trimmedMean(list(a[0], "trimmedMean"), q1(a[1], "trimmedMean の割合"))))
	},
	eq: compare("eq", (c) => c === 0),
	ne: compare("ne", (c) => c !== 0),
	lt: compare("lt", (c) => c < 0),
	le: compare("le", (c) => c <= 0),
	gt: compare("gt", (c) => c > 0),
	ge: compare("ge", (c) => c >= 0),
	prod: null,
	int: null,
	fn: null
};
const OPS = Object.fromEntries(Object.entries(BASE).map(([k, op]) => [k, op && QUANTITY[k] ? {
	...op,
	quantity: QUANTITY[k]
} : op]));
const P = (id, op, params, definition) => ({
	id,
	kind: "pure",
	params,
	definition,
	impl: { op }
});
const Cop = (id, op, params, definition) => ({
	id,
	kind: "composite",
	params,
	definition,
	impl: { op }
});
const Ct = (id, params, definition, tree) => ({
	id,
	kind: "composite",
	params,
	definition,
	impl: { tree }
});
const c = (call, ...args) => ({
	call,
	args
});
const p = (param) => ({ param });
const n = (num) => ({ num });
const CATALOG = [
	P("P-ADD", "add", ["a", "b"], "a＋b（根が混ざれば近い値）"),
	P("P-SUB", "sub", ["a", "b"], "a−b（根が混ざれば近い値）"),
	P("P-MUL", "mul", ["a", "b"], "a×b"),
	P("P-DIV", "div", ["a", "b"], "a÷b（b＝0 は断る）"),
	P("P-NEG", "neg", ["a"], "−a"),
	P("P-POW-INT", "pow", ["a", "k"], "a の k 乗（k は整数）"),
	P("P-SQRT", "sqrt", ["a"], "a の正の平方根（a≧0）"),
	P("P-ABS", "abs", ["a"], "|a|"),
	P("P-FLOOR", "floor", ["a"], "a 以下の最大の整数"),
	P("P-CEIL", "ceil", ["a"], "a 以上の最小の整数"),
	P("P-FLOOR-DIV", "floorDiv", ["a", "b"], "⌊a÷b⌋"),
	P("P-MOD", "mod", ["a", "b"], "a−b·⌊a÷b⌋"),
	P("P-ROUND-HALF-AWAY-FROM-ZERO", "round", ["a", "digits"], "小数第 digits 位への四捨五入（ちょうど半分は 0 から遠い方へ。digits は 0〜20 の整数）"),
	P("P-EQ", "eq", ["a", "b"], "a＝b なら 1、でなければ 0"),
	P("P-LT", "lt", ["a", "b"], "a＜b なら 1、でなければ 0"),
	P("P-LE", "le", ["a", "b"], "a≦b なら 1、でなければ 0"),
	P("P-SUM", "sum", ["xs"], "並びの合計 Σx"),
	P("P-COUNT", "count", ["xs"], "並びの個数 n"),
	P("P-PRODUCT", "product", ["xs"], "並びの積 Πx（空なら 1）"),
	P("P-MAX", "max", ["xs"], "並びの最大"),
	P("P-MIN", "min", ["xs"], "並びの最小"),
	P("P-AT", "at", ["xs", "i"], "並びの i 番目（0 から）"),
	P("P-ADD-EACH", "addEach", ["xs", "k"], "各要素に k を足した並び"),
	P("P-DIV-EACH", "divEach", ["xs", "k"], "各要素を k で割った並び"),
	P("P-MUL-EACH", "mulEach", ["xs", "k"], "各要素に k を掛けた並び"),
	P("P-COUNT-IN-RANGE-LEFT-CLOSED", "countInRange", [
		"xs",
		"a",
		"b"
	], "a 以上 b 未満の個数"),
	P("P-COUNT-BELOW", "countBelow", ["xs", "b"], "b 未満の個数"),
	P("P-SORT-ASC", "sort", ["xs"], "小さい順に並べ直した並び（順位の何番目かは P-AT で取り出す）"),
	P("P-CUMSUM", "cumsum", ["xs"], "累積和の並び"),
	P("P-COUNT-BINS-LEFT-CLOSED", "countBins", [
		"xs",
		"lo",
		"w"
	], "lo＋k·w 以上 lo＋(k＋1)·w 未満に入る個数の並び（lo から最大の値を含む階級まで）"),
	P("P-COUNTS-MEDIAN-POSITIONS", "countsMedian", ["counts"], "度数の並びで、(n＋1)÷2 番目の切り捨てと切り上げが入る段階の番号（0 から）の 2 つ"),
	Cop("C-MEAN", "mean", ["xs"], "Σx÷n"),
	Cop("C-MEDIAN", "median", ["xs"], "小さい順に並べた真ん中（偶数個なら真ん中 2 つの平均）"),
	Cop("C-MODES-ALL-TIED", "modes", ["xs"], "いちばん多く出る値の全部（どれも 1 回ずつなら全部）"),
	Cop("C-MODES-REPEATED", "modesRepeated", ["xs"], "いちばん多く出る値の全部（どれも 1 回ずつなら無し）"),
	Cop("C-QUARTILES-HALVES", "quartiles", ["xs"], "Q1・Q2・Q3（中央値を除いた下半分・上半分の中央値）"),
	Cop("C-QUANTILE-LINEAR", "quantile", ["xs", "p"], "1＋p(n−1) 番目を前後の値で直線に補間"),
	Cop("C-TRIMMED-MEAN", "trimmedMean", ["xs", "p"], "両端から ⌊n·p⌋ 個ずつ除いた残りの平均"),
	Cop("C-RANGE", "range", ["xs"], "最大−最小"),
	Cop("C-SUM-SQ", "sumSq", ["xs"], "Σ(x−x̄)²"),
	Cop("C-VAR-N", "dataVar", ["xs"], "Σ(x−x̄)²÷n"),
	Cop("C-VAR-N1", "unbiasedVar", ["xs"], "Σ(x−x̄)²÷(n−1)"),
	Cop("C-SD-N", "dataSd", ["xs"], "√(Σ(x−x̄)²÷n)"),
	Cop("C-SD-N1", "sampleSd", ["xs"], "√(Σ(x−x̄)²÷(n−1))"),
	Cop("C-CV-N1", "cv", ["xs"], "√(Σ(x−x̄)²÷(n−1))÷x̄"),
	Cop("C-GEOMETRIC-MEAN", "geometricMean", ["xs"], "(Πx)^(1/n)（値はすべて正）"),
	Cop("C-HARMONIC-MEAN", "harmonicMean", ["xs"], "n÷Σ(1/x)（値はすべて正）"),
	Cop("C-WEIGHTED-MEAN", "weightedMean", ["xs", "ws"], "Σw·x÷Σw"),
	Ct("C-RELATIVE-CHANGE", ["before", "after"], "(after−before)÷before", c("P-DIV", c("P-SUB", p("after"), p("before")), p("before"))),
	Ct("C-CHAIN-RATE-2", ["r1", "r2"], "(1＋r1)(1＋r2)−1", c("P-SUB", c("P-MUL", c("P-ADD", n("1"), p("r1")), c("P-ADD", n("1"), p("r2"))), n("1"))),
	Ct("C-BACK-RATE", ["r"], "1÷(1＋r)−1", c("P-SUB", c("P-DIV", n("1"), c("P-ADD", n("1"), p("r"))), n("1"))),
	Ct("C-GROWTH-GEOMETRIC", ["rs"], "(Π(1＋r))^(1/n)−1", c("P-SUB", c("C-GEOMETRIC-MEAN", c("P-ADD-EACH", p("rs"), n("1"))), n("1"))),
	Ct("C-RELATIVE-FREQUENCIES", ["counts"], "各度数÷度数の合計", c("P-DIV-EACH", p("counts"), c("P-SUM", p("counts")))),
	Ct("C-RATIOS-TO-FIRST", ["xs"], "各要素÷最初の要素（指数は、これに 100 を掛けたもの）", c("P-DIV-EACH", p("xs"), c("P-AT", p("xs"), n("0")))),
	Ct("C-SHARE-IN-RANGE-LEFT-CLOSED", [
		"xs",
		"a",
		"b"
	], "a 以上 b 未満の個数÷個数", c("P-DIV", c("P-COUNT-IN-RANGE-LEFT-CLOSED", p("xs"), p("a"), p("b")), c("P-COUNT", p("xs")))),
	Ct("C-SHARE-BELOW", ["xs", "b"], "b 未満の個数÷個数（累積相対度数）", c("P-DIV", c("P-COUNT-BELOW", p("xs"), p("b")), c("P-COUNT", p("xs")))),
	Ct("C-CUMULATIVE-RELATIVE-FREQUENCIES", ["counts"], "累積度数÷度数の合計", c("P-DIV-EACH", c("P-CUMSUM", p("counts")), c("P-SUM", p("counts"))))
];
const BY_ID = new Map(CATALOG.map((e) => [e.id, e]));
function run(id, args, via) {
	const e = BY_ID.get(id);
	if (!e) throw new RangeError(`ID ${id} は一覧に無い`);
	if (args.length !== e.params.length) throw new RangeError(`${id} は ${e.params.length} 個の引数を取る（今 ${args.length} 個）`);
	if (!via.includes(id)) via.push(id);
	if ("op" in e.impl) {
		const op = OPS[e.impl.op];
		if (!op) throw new RangeError(`${id} の実装 ${e.impl.op} が無い`);
		return op.apply(args);
	}
	const env = new Map(e.params.map((k, i) => [k, args[i]]));
	const ev = (node) => {
		if ("num" in node) return exact(q(node.num));
		if ("param" in node) {
			if (!env.has(node.param)) throw new RangeError(`${id} の木に知らない引数 ${node.param}`);
			return env.get(node.param);
		}
		return run(node.call, node.args.map(ev), via);
	};
	return ev(e.impl.tree);
}
/** ID で関数を呼ぶ。投げずに、値か断った理由を返す。via は通った ID（呼んだ順）。 */
function call(id, args) {
	const via = [];
	try {
		return {
			ok: true,
			value: run(id, args, via),
			via
		};
	} catch (e) {
		return {
			ok: false,
			reason: e instanceof Error ? e.message : String(e)
		};
	}
}
// src/check.ts
/** 定義の本・元のデータの側の誤り（データの名前・定義・ID が無い、輪）。Tally が値を断ったのとは分ける：これは「求められない」として通さない */
var BookError = class extends Error {};
const KNOWN = new Set(CATALOG.map((e) => e.id));
/** 段 3 に数えてよい出どころか（外の種類で、文献・公の答えは場所まで書いた物） */
function externalSource(s) {
	if (typeof s === "string") return false;
	if (s.kind === "持ち主") return s.where.trim() !== "";
	if (s.kind === "文献" || s.kind === "公の答え") return s.where.trim() !== "" && (s.locator ?? "").trim() !== "";
	return false;
}
const sourceText = (s) => typeof s === "string" ? s : `${s.kind}：${s.where}${s.locator ? `・${s.locator}` : ""}`;
function evaluator(defs, raw) {
	const byId = new Map(defs.map((d) => [d.id, d]));
	const ev = (e, seen) => {
		if ("num" in e) return core_exports.exact(core_exports.q(e.num));
		if ("data" in e) {
			const v = raw[e.data];
			if (v === void 0) throw new BookError(`元のデータ ${e.data} が無い`);
			return Array.isArray(v) ? v.map((s) => core_exports.exact(core_exports.q(s))) : core_exports.exact(core_exports.q(v));
		}
		if ("def" in e) {
			if (seen.includes(e.def)) throw new BookError(`定義の輪：${[...seen, e.def].join(" → ")}`);
			const d = byId.get(e.def);
			if (!d) throw new BookError(`定義 ${e.def} が無い`);
			return ev(d.expr, [...seen, e.def]);
		}
		if ("if" in e) {
			const c = ev(e.if, seen);
			const is = (k) => {
				if (Array.isArray(c)) return false;
				const r = call("P-EQ", [c, core_exports.exact(core_exports.q(k))]);
				return r.ok && !Array.isArray(r.value) && core_exports.toFraction(r.value.value) === "1";
			};
			if (is("1")) return ev(e.then, seen);
			if (is("0")) return ev(e.else, seen);
			throw new BookError("場合分けの条件が 0 でも 1 でもない");
		}
		if (!KNOWN.has(e.call)) throw new BookError(`関数の一覧に ${e.call} が無い`);
		const r = call(e.call, e.args.map((a) => ev(a, seen)));
		if (!r.ok) throw new Error(`${e.call}：${r.reason}`);
		return r.value;
	};
	return (e) => ev(e, []);
}
/** 書式（num:d・pct:d・pctabs:d）どおりの文字を、照合の側で作り直す。 */
function format(v, fmt) {
	const m = /^(num|pct|pctabs):(\d+)$/.exec(fmt);
	if (!m) throw new Error(`書式 ${fmt} を読めない`);
	if (Array.isArray(v)) throw new Error("並びは文字にしない");
	let x = v;
	const one = (id, args) => {
		const r = call(id, args);
		if (!r.ok) throw new Error(`${id}：${r.reason}`);
		return r.value;
	};
	if (m[1] === "pctabs") x = one("P-ABS", [x]);
	if (m[1] !== "num") x = one("P-MUL", [x, core_exports.exact(core_exports.q("100"))]);
	return present_exports.fixed(x, Number(m[2])).text.replace(/^-/, "−");
}
const same = (a, b) => {
	if (Array.isArray(a) || Array.isArray(b)) return false;
	const x = a, y = b;
	if (x.kind === "exact" && y.kind === "exact") return core_exports.toFraction(x.value) === core_exports.toFraction(y.value);
	return Math.abs(core_exports.realToNumber(x) - core_exports.realToNumber(y)) <= 1e-12 * Math.max(1, Math.abs(core_exports.realToNumber(y)));
};
const show = (v) => Array.isArray(v) ? "[並び]" : v.kind === "exact" ? core_exports.toFraction(v.value) : String(core_exports.realToNumber(v));
const markRx = /<(span|text|tspan)\b([^>]*\bdata-(?:def|data)="[^"]*"[^>]*)>([^<]*)<\/\1>/g;
const attr = (a, k) => new RegExp(`\\b${k}="([^"]*)"`).exec(a)?.[1];
const fails = (e) => e instanceof Error ? e.message : String(e);
/** data-args="名前=元の名前;名前=元の名前" を読む（読めない形は投げる） */
function parseArgs(s) {
	const out = {};
	for (const part of s.split(";").map((x) => x.trim()).filter(Boolean)) {
		const m = /^([^=\s]+)\s*=\s*([^=\s]+)$/.exec(part);
		if (!m) throw new Error(`data-args を読めない：${s}`);
		out[m[1]] = m[2];
	}
	return out;
}
/** ページの文字から印を拾う。印に書けるのは data-def／data-data・data-fmt・data-refused・data-args（読み替え）・data-at（並びの何番目。0 から） */
function parseMarks(page) {
	return [...page.matchAll(markRx)].map((m) => {
		const a = m[2];
		const kind = attr(a, "data-def") !== void 0 ? "def" : "data";
		const refused = attr(a, "data-refused"), fmt = attr(a, "data-fmt"), args = attr(a, "data-args"), at = attr(a, "data-at");
		let parsed;
		let bad;
		try {
			parsed = args !== void 0 ? parseArgs(args) : void 0;
		} catch (e) {
			bad = fails(e);
		}
		return {
			kind,
			id: attr(a, `data-${kind}`),
			text: m[3],
			...fmt !== void 0 ? { fmt } : {},
			...refused !== void 0 ? { refused } : {},
			...parsed ? { args: parsed } : {},
			...bad ? { args: { "（読めない data-args）": bad } } : {},
			...at !== void 0 ? { at } : {}
		};
	});
}
function inRange(d, v) {
	const r = d.range;
	if (!r) return void 0;
	if (Array.isArray(v)) return "値域は数に書く（並びには書けない）";
	const x = v;
	const num = (s) => core_exports.exact(core_exports.q(s));
	const cmp = (a, b) => {
		const lt = call("P-LT", [a, b]), eq = call("P-EQ", [a, b]);
		if (!lt.ok || !eq.ok) throw new Error("値域を比べられない");
		return same(lt.value, num("1")) ? -1 : same(eq.value, num("1")) ? 0 : 1;
	};
	const open = r.open ?? [];
	if (r.min !== void 0) {
		const c = cmp(x, num(r.min));
		if (c < 0 || c === 0 && open.includes("min")) return `${show(x)} が下の端 ${r.min} より小さい（${r.why}）`;
	}
	if (r.max !== void 0) {
		const c = cmp(x, num(r.max));
		if (c > 0 || c === 0 && open.includes("max")) return `${show(x)} が上の端 ${r.max} より大きい（${r.why}）`;
	}
}
/** 読み替え（args）を当てた元のデータ。 */
function withArgs(raw, args) {
	if (!args) return raw;
	const out = { ...raw };
	for (const [k, v] of Object.entries(args)) {
		if (raw[v] === void 0) throw new Error(`読み替え ${k} → ${v}：元のデータ ${v} が無い`);
		out[k] = raw[v];
	}
	return out;
}
/** 印 1 つを、定義の本と元のデータで計算し直して比べる。 */
function checkMark(defs, raw, m) {
	const base = {
		kind: m.kind,
		id: m.id,
		page: m.text,
		...m.fmt !== void 0 ? { fmt: m.fmt } : {},
		...m.page !== void 0 ? { where: m.page } : {}
	};
	if (m.args && "（読めない data-args）" in m.args) return {
		...base,
		ok: false,
		level: 0,
		why: m.args["（読めない data-args）"]
	};
	let r;
	try {
		r = withArgs(raw, m.args);
	} catch (e) {
		return {
			...base,
			ok: false,
			level: 0,
			why: fails(e)
		};
	}
	if (m.kind === "data") {
		let v = r[m.id];
		if (m.at !== void 0) {
			if (!Array.isArray(v)) return {
				...base,
				ok: false,
				level: 0,
				why: `data-at は並びの元のデータに付ける（${m.id} は並びでない）`
			};
			if (!/^\d+$/.test(m.at) || Number(m.at) >= v.length) return {
				...base,
				ok: false,
				level: 0,
				why: `data-at ${m.at} は 0 以上 ${v.length - 1} 以下の整数`
			};
			v = v[Number(m.at)];
		}
		const ok = m.refused === void 0 && typeof v === "string" && v === m.text;
		return {
			...base,
			expected: typeof v === "string" ? v : void 0,
			ok,
			level: 0,
			...ok ? {} : { why: m.refused ?? (Array.isArray(v) ? "並びの元のデータ：何番目かを data-at に書く" : "元のデータと違う") }
		};
	}
	const d = defs.find((x) => x.id === m.id);
	try {
		if (!d) throw new Error(`定義 ${m.id} が無い`);
		if (m.fmt === void 0) throw new Error("書式（fmt）が無い");
		let value;
		try {
			value = evaluator(defs, r)(d.expr);
		} catch (e) {
			if (e instanceof BookError) return {
				...base,
				ok: false,
				level: 0,
				why: `定義の本・元のデータの誤り（求められないとは扱わない）：${e.message}`
			};
			const declared = (d.refuse_when ?? []).find((w) => {
				try {
					return same(evaluator(defs, r)(w.when), core_exports.exact(core_exports.q("1")));
				} catch {
					return false;
				}
			});
			if (declared && m.refused !== void 0) return {
				...base,
				ok: true,
				level: 0,
				expected: "（求められない）",
				refusedAs: declared.why,
				why: `求められない：${declared.why}（${fails(e)}）`
			};
			if (declared) return {
				...base,
				ok: false,
				level: 0,
				why: `求められない状態（${declared.why}）なのに、ページは数を出した`
			};
			return {
				...base,
				ok: false,
				level: 0,
				why: `求められない（定義の本に書いた状態ではない）：${fails(e)}`
			};
		}
		if (m.refused !== void 0) return {
			...base,
			ok: false,
			level: 1,
			why: `ページは求められないと出したが、照合では求められる（${m.refused}）`
		};
		const want = format(value, m.fmt);
		const outside = inRange(d, value);
		const ok = want === m.text && outside === void 0;
		const exs = d.examples ?? [];
		const exOk = exs.some((x) => externalSource(x.source)) && exs.every((x) => format(evaluator(defs, x.data)(d.expr), "num:12") === format(core_exports.exact(core_exports.q(x.answer)), "num:12"));
		return {
			...base,
			expected: want,
			ok,
			level: ok ? exOk ? 3 : 2 : 1,
			...ok ? {} : { why: outside ?? "ページの文字が定義どおりでない" }
		};
	} catch (e) {
		return {
			...base,
			ok: false,
			level: 0,
			why: fails(e)
		};
	}
}
/** 定義の本そのものの確かめ：恒等式・値域・出どころの例。恒等式と値域は、元のデータと出どころの例のデータの両方で当てる（1 組のデータで偶然合うのを避ける）。 */
function checkBook(defs, raw) {
	const identities = [];
	const examples = [];
	const ranges = [];
	const dataSets = [{
		on: "ページの元のデータ",
		raw
	}, ...defs.flatMap((d) => (d.examples ?? []).map((x) => ({
		on: `出どころの例（${d.id}・${sourceText(x.source)}）`,
		raw: {
			...raw,
			...x.data
		}
	})))];
	for (const d of defs) {
		for (const idn of d.identities ?? []) for (const ds of dataSets) {
			let a, b;
			try {
				a = evaluator(defs, ds.raw)(d.expr);
			} catch {
				continue;
			}
			try {
				b = evaluator(defs, ds.raw)(idn.equals);
				identities.push({
					def: d.id,
					why: `${idn.why}（${ds.on}）`,
					ok: same(a, b),
					...same(a, b) ? {} : { detail: `${show(a)} ／ ${show(b)}` }
				});
			} catch (e) {
				identities.push({
					def: d.id,
					why: `${idn.why}（${ds.on}）`,
					ok: false,
					detail: fails(e)
				});
			}
		}
		if (d.range) for (const ds of dataSets) {
			let v;
			try {
				v = evaluator(defs, ds.raw)(d.expr);
			} catch {
				continue;
			}
			try {
				const out = inRange(d, v);
				ranges.push({
					def: d.id,
					on: ds.on,
					ok: out === void 0,
					...out ? { detail: out } : {}
				});
			} catch (e) {
				ranges.push({
					def: d.id,
					on: ds.on,
					ok: false,
					detail: fails(e)
				});
			}
		}
		for (const x of d.examples ?? []) try {
			const got = evaluator(defs, x.data)(d.expr);
			const ok = same(got, core_exports.exact(core_exports.q(x.answer)));
			examples.push({
				def: d.id,
				source: sourceText(x.source),
				ok,
				...ok ? {} : { detail: `${show(got)} ／ 出どころ ${x.answer}` }
			});
		} catch (e) {
			examples.push({
				def: d.id,
				source: sourceText(x.source),
				ok: false,
				detail: fails(e)
			});
		}
	}
	return {
		identities,
		examples,
		ranges
	};
}
/**
* 印の無い数を数える（2026-12-11。数え方の決まり）。
* 何を数とみなすか：本文の中の、数字の並び（全角も。小数点・桁区切りのコンマを含む）。迷う物は数える（見逃すより、数えすぎて目に見える方がよい）。
* 数えない物（数でない、と確かに言える物だけ）：
*   1. 印の中（照合する）と、タグの中（図の座標・大きさなどの属性）
*   2. 見出し（# で始まる行、<h1>〜<h6>）
*   3. 番号の語：第N章・節・部・問・項・版、N章・N節（「6.4節」「第6章」「7章」）、§N.N
*   4. 日付と時刻：N年・N月・N月N日・YYYY-MM-DD・YYYY/MM/DD・H:MM（「20日」だけは場面の数かもしれないので数える）
*   5. 記号の付いた番号・ID：英字で始まる語に続く数（U04・CH-06・TERM-12・x2・x_1）と # に続く数（#792）、コードの中（`…`・<code>）。
*      - は、前に英字があるときだけ ID の一部とみなす（25-10・100-80・-5 の数は数える）
*   6. 行の頭の箇条書きの番号（「1. 」「1) 」）
* 「7.2」のような節の参照は、本文に裸で書くと数に数える。数えたくなければ「7.2節」か「§7.2」と書く。
*/
function countUnmarked(page) {
	let t = page.replace(markRx, "□");
	t = t.replace(/<code\b[^>]*>[\s\S]*?<\/code>/g, " ").replace(/`[^`\n]*`/g, " ");
	t = t.replace(/<h[1-6]\b[^>]*>[\s\S]*?<\/h[1-6]>/g, " ");
	t = t.replace(/<[^>]*>/g, " ");
	t = t.split("\n").filter((l) => !/^\s*#/.test(l)).map((l) => l.replace(/^(\s*)[0-9０-９]+[.)．）]\s/, "$1 ")).join("\n");
	const D = "[0-9０-９]";
	const skip = [
		new RegExp(`第${D}+(?:[.．]${D}+)*\\s*(?:章|節|部|問|項|版)`, "g"),
		new RegExp(`${D}+(?:[.．]${D}+)*\\s*(?:章|節)`, "g"),
		new RegExp(`§\\s*${D}+(?:[.．]${D}+)*`, "g"),
		new RegExp(`${D}{4}[-/]${D}{1,2}[-/]${D}{1,2}`, "g"),
		new RegExp(`${D}+\\s*月\\s*${D}+\\s*日`, "g"),
		new RegExp(`${D}+\\s*(?:年|月)`, "g"),
		new RegExp(`${D}{1,2}[:：]${D}{2}`, "g"),
		new RegExp(`(?:[A-Za-z][A-Za-z_\\-]*|#)${D}+(?:[A-Za-z_\\-]+${D}*)*`, "g")
	];
	for (const rx of skip) t = t.replace(rx, (m) => " ".repeat(m.length));
	return [...t.matchAll(/[0-9０-９]+(?:[,，][0-9０-９]{3})*(?:[.．][0-9０-９]+)?/g)].map((m) => ({
		text: m[0],
		around: t.slice(Math.max(0, m.index - 12), m.index + m[0].length + 12).replace(/\s+/g, " ").trim()
	}));
}
// src/site.ts
/** 入力を照らす。投げない（読めない印は、その印の理由になる）。 */
function checkSite(input, limits = {}) {
	const defs = input.definitions.definitions;
	const inputErrors = [];
	if (input.pages.length === 0) inputErrors.push("本文が 1 節も無い（確かめる物が無い）");
	const findings = input.pages.flatMap((p) => parseMarks(p.text).map((m) => ({
		...checkMark(defs, input.data, {
			...m,
			page: p.page
		}),
		at: p.page
	})));
	if (input.pages.length > 0 && findings.length === 0) inputErrors.push("本文から印が 1 つも拾えない（build が印を書き出していない）");
	const b = checkBook(defs, input.data);
	const book = [
		...b.identities.filter((x) => !x.ok).map((x) => ({
			kind: "恒等式",
			def: x.def,
			detail: `${x.why}：${x.detail ?? ""}`
		})),
		...b.ranges.filter((x) => !x.ok).map((x) => ({
			kind: "値域",
			def: x.def,
			detail: `${x.on}：${x.detail ?? ""}`
		})),
		...b.examples.filter((x) => !x.ok).map((x) => ({
			kind: "出どころの例",
			def: x.def,
			detail: `${x.source}：${x.detail ?? ""}`
		}))
	];
	const unmarked = input.pages.map((t) => {
		const items = countUnmarked(t.text);
		const limit = limits[t.page] ?? 0;
		return {
			page: t.page,
			count: items.length,
			limit,
			over: items.length > limit,
			items
		};
	});
	const names = new Set(input.pages.map((p) => p.page));
	const limitErrors = Object.keys(limits).filter((k) => !names.has(k)).map((k) => `上限の表の ${k} は本文に無い（節の名前が変わった・消えた）`);
	const mismatches = findings.filter((f) => !f.ok).map((f) => ({
		page: f.at,
		id: f.id,
		...f.fmt ? { fmt: f.fmt } : {},
		...f.expected !== void 0 ? { expected: f.expected } : {},
		actual: f.page,
		why: f.why ?? ""
	}));
	const refused = findings.filter((f) => f.ok && f.refusedAs !== void 0).map((f) => ({
		page: f.at,
		id: f.id,
		why: f.refusedAs
	}));
	const byLevel = {};
	for (const f of findings) if (f.ok && f.kind === "def" && f.refusedAs === void 0) byLevel[`段${f.level}`] = (byLevel[`段${f.level}`] ?? 0) + 1;
	return {
		ok: inputErrors.length === 0 && mismatches.length === 0 && book.length === 0 && !unmarked.some((u) => u.over) && limitErrors.length === 0,
		inputErrors,
		mismatches,
		refused,
		book,
		unmarked,
		limitErrors,
		summary: {
			pages: input.pages.length,
			marks: findings.length,
			matched: findings.filter((f) => f.ok).length,
			byLevel,
			refused: refused.length,
			unmarked: unmarked.reduce((s, u) => s + u.count, 0),
			book: {
				identities: b.identities.length,
				ranges: b.ranges.length,
				examples: b.examples.length
			}
		}
	};
}
function readJson(path) {
	return JSON.parse(readFileSync(path, "utf8"));
}
/** 入力を読む。本文は texts.json（[{page, text}]）か、--html のフォルダーの .html（page はフォルダーからの道。.html を除く）。
*  marks.json は読まない（印は本文から拾う）。置いてあれば、古い形のままの誤りとして止める。 */
function readSite(dir, htmlDir) {
	if (existsSync(join(dir, "marks.json"))) throw new Error("marks.json は使わない（印は本文から拾う。docs/using.md）。消して、本文に印を残す");
	let pages;
	if (htmlDir) {
		const files = (d) => readdirSync(d).flatMap((f) => statSync(join(d, f)).isDirectory() ? files(join(d, f)) : [join(d, f)]);
		pages = files(htmlDir).filter((f) => f.endsWith(".html")).sort().map((f) => ({
			page: relative(htmlDir, f).replace(/\\/g, "/").replace(/\.html$/, ""),
			text: readFileSync(f, "utf8")
		}));
	} else {
		if (!existsSync(join(dir, "texts.json"))) throw new Error("texts.json が無い（本文を書き出すか、--html で公開するページのフォルダーを指す）");
		pages = readJson(join(dir, "texts.json"));
	}
	return {
		definitions: readJson(join(dir, "definitions.json")),
		data: readJson(join(dir, "data.json")),
		pages
	};
}
function main(argv) {
	const opt = (k) => {
		const i = argv.indexOf(k);
		return i >= 0 ? argv[i + 1] : void 0;
	};
	const dir = opt("--dir");
	if (!dir) {
		console.error("使い方：node assure-check.mjs --dir out/site/assure [--html ページのフォルダー] [--limits 上限.json] [--json 報告.json]");
		return 2;
	}
	let input, limits = {};
	try {
		input = readSite(dir, opt("--html"));
		const l = opt("--limits");
		if (l) limits = readJson(l);
	} catch (e) {
		console.error(`✗ 入力を読めない：${e instanceof Error ? e.message : String(e)}`);
		return 2;
	}
	const r = checkSite(input, limits);
	const out = opt("--json");
	if (out) writeFileSync(out, JSON.stringify(r, null, 1) + "\n");
	const s = r.summary;
	for (const e of r.inputErrors) console.log(`✗ 入力：${e}`);
	console.log(`節 ${s.pages}・印 ${s.marks}・一致 ${s.matched}（${Object.entries(s.byLevel).map(([k, v]) => `${k} ${v}`).join("・") || "—"}・求められない ${s.refused}）・印の無い数 ${s.unmarked}`);
	for (const x of r.mismatches) console.log(`✗ ${x.page} ${x.id}${x.fmt ? `|${x.fmt}` : ""}：ページ ${x.actual} ／ 照合 ${x.expected ?? "—"}：${x.why}`);
	for (const x of r.book) console.log(`✗ 定義の本（${x.kind}）${x.def}：${x.detail}`);
	for (const u of r.unmarked.filter((u) => u.over)) console.log(`✗ ${u.page}：印の無い数 ${u.count}（上限 ${u.limit}${u.limit === 0 ? "。上限の表に無い節は 0" : ""}）`);
	for (const e of r.limitErrors) console.log(`✗ ${e}`);
	console.log(r.ok ? "✓ 照合 OK" : "✗ 照合で止める");
	return r.inputErrors.length ? 2 : r.ok ? 0 : 1;
}
if ((() => {
	try {
		return process.argv[1] !== void 0 && import.meta.url === pathToFileURL(realpathSync(process.argv[1])).href;
	} catch {
		return false;
	}
})()) process.exitCode = main(process.argv.slice(2));
export { checkSite, readSite };
