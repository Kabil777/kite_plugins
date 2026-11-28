"""Unit conversion, design DPI, pace, chemistry molar mass, and physical constant engine for KITE."""
import math
import re
from typing import Callable, Dict, Optional, Tuple


def format_unit_val(val: float) -> str:
    """Format floating point unit values cleanly."""
    if abs(val - round(val)) < 1e-9 and abs(val) < 1e15:
        return f"{int(round(val)):,}"
    if 0.0001 <= abs(val) < 1_000_000:
        s = f"{val:.6f}".rstrip('0').rstrip('.')
        if '.' in s and len(s.split('.')[1]) > 4:
            s = f"{val:.4f}".rstrip('0').rstrip('.')
        if '.' in s:
            int_part, dec_part = s.split('.', 1)
            if len(int_part.lstrip('-')) > 3:
                return f"{int(int_part):,}.{dec_part}"
        return s
    return f"{val:.4e}"


def format_duration_seconds(seconds: float) -> str:
    """Format seconds into human readable duration: e.g. 22 hours 13 min 20 s."""
    sec = int(round(seconds))
    days, sec = divmod(sec, 86400)
    hours, sec = divmod(sec, 3600)
    mins, sec = divmod(sec, 60)

    parts = []
    if days > 0:
        parts.append(f"{days} {'day' if days == 1 else 'days'}")
    if hours > 0:
        parts.append(f"{hours} {'hour' if hours == 1 else 'hours'}")
    if mins > 0:
        parts.append(f"{mins} min")
    if sec > 0 or not parts:
        parts.append(f"{sec} s")
    return " ".join(parts)


# --- 1. Linear Unit Systems (Ratio to standard SI / base unit) ---

LENGTH_UNITS = {
    'm': 1.0, 'meter': 1.0, 'meters': 1.0, 'metre': 1.0, 'metres': 1.0,
    'km': 1000.0, 'kilometer': 1000.0, 'kilometers': 1000.0, 'kilometre': 1000.0, 'kilometres': 1000.0,
    'cm': 0.01, 'centimeter': 0.01, 'centimeters': 0.01, 'centimetre': 0.01, 'centimetres': 0.01,
    'mm': 0.001, 'millimeter': 0.001, 'millimeters': 0.001, 'millimetre': 0.001, 'millimetres': 0.001,
    'um': 1e-6, 'μm': 1e-6, 'micrometer': 1e-6, 'micrometers': 1e-6, 'micron': 1e-6, 'microns': 1e-6,
    'nm': 1e-9, 'nanometer': 1e-9, 'nanometers': 1e-9,
    'in': 0.0254, 'inch': 0.0254, 'inches': 0.0254, '"': 0.0254, 'pt': 0.0254 / 72.0, 'point': 0.0254 / 72.0,
    'ft': 0.3048, 'foot': 0.3048, 'feet': 0.3048, "'": 0.3048,
    'yd': 0.9144, 'yard': 0.9144, 'yards': 0.9144,
    'mi': 1609.344, 'mile': 1609.344, 'miles': 1609.344,
    'nmi': 1852.0, 'nautical mile': 1852.0, 'nautical miles': 1852.0,
    'chain': 20.1168, 'chains': 20.1168,
    'rod': 5.0292, 'rods': 5.0292,
    'furlong': 201.168, 'furlongs': 201.168,
    'lightyear': 9.4607304725808e15, 'lightyears': 9.4607304725808e15, 'ly': 9.4607304725808e15,
    'au': 149597870700.0, 'astronomical unit': 149597870700.0,
}

AREA_UNITS = {
    'm2': 1.0, 'm²': 1.0, 'sqm': 1.0, 'sq m': 1.0, 'square meter': 1.0, 'square meters': 1.0,
    'km2': 1e6, 'km²': 1e6, 'sqkm': 1e6, 'sq km': 1e6, 'square kilometer': 1e6, 'square kilometers': 1e6,
    'cm2': 1e-4, 'cm²': 1e-4, 'sqcm': 1e-4, 'sq cm': 1e-4,
    'mm2': 1e-6, 'mm²': 1e-6, 'sqmm': 1e-6, 'sq mm': 1e-6,
    'ft2': 0.09290304, 'ft²': 0.09290304, 'sqft': 0.09290304, 'sq ft': 0.09290304, 'square foot': 0.09290304, 'square feet': 0.09290304,
    'in2': 0.00064516, 'in²': 0.00064516, 'sqin': 0.00064516, 'sq in': 0.00064516, 'square inch': 0.00064516, 'square inches': 0.00064516,
    'yd2': 0.83612736, 'yd²': 0.83612736, 'sqyd': 0.83612736, 'sq yd': 0.83612736, 'square yard': 0.83612736, 'square yards': 0.83612736,
    'mi2': 2589988.110336, 'mi²': 2589988.110336, 'sqmi': 2589988.110336, 'sq mi': 2589988.110336, 'square mile': 2589988.110336, 'square miles': 2589988.110336,
    'acre': 4046.8564224, 'acres': 4046.8564224,
    'ha': 10000.0, 'hectare': 10000.0, 'hectares': 10000.0,
}

MASS_UNITS = {
    'kg': 1.0, 'kilogram': 1.0, 'kilograms': 1.0, 'kilo': 1.0, 'kilos': 1.0,
    'g': 0.001, 'gram': 0.001, 'grams': 0.001,
    'mg': 1e-6, 'milligram': 1e-6, 'milligrams': 1e-6,
    'ug': 1e-9, 'μg': 1e-9, 'microgram': 1e-9, 'micrograms': 1e-9,
    't': 1000.0, 'tonne': 1000.0, 'tonnes': 1000.0, 'metric ton': 1000.0, 'metric tons': 1000.0,
    'lb': 0.45359237, 'lbs': 0.45359237, 'pound': 0.45359237, 'pounds': 0.45359237,
    'oz': 0.028349523125, 'ounce': 0.028349523125, 'ounces': 0.028349523125,
    'stone': 6.35029318, 'stones': 6.35029318, 'st': 6.35029318,
    'ton': 907.18474, 'tons': 907.18474, 'short ton': 907.18474,
}

VOLUME_UNITS = {
    'l': 1.0, 'L': 1.0, 'liter': 1.0, 'liters': 1.0, 'litre': 1.0, 'litres': 1.0,
    'ml': 0.001, 'mL': 0.001, 'milliliter': 0.001, 'milliliters': 0.001, 'millilitre': 0.001, 'millilitres': 0.001,
    'cl': 0.01, 'centiliter': 0.01, 'centiliters': 0.01,
    'dl': 0.1, 'deciliter': 0.1, 'deciliters': 0.1,
    'm3': 1000.0, 'm³': 1000.0, 'cubic meter': 1000.0, 'cubic meters': 1000.0,
    'cm3': 0.001, 'cm³': 0.001, 'cc': 0.001,
    'gal': 3.785411784, 'gallon': 3.785411784, 'gallons': 3.785411784,
    'qt': 0.946352946, 'quart': 0.946352946, 'quarts': 0.946352946,
    'pt': 0.473176473, 'pint': 0.473176473, 'pints': 0.473176473,
    'cup': 0.2365882365, 'cups': 0.2365882365,
    'us legal cup': 0.24, 'us legal cups': 0.24, 'legal cup': 0.24, 'legal cups': 0.24,
    'fl oz': 0.0295735295625, 'floz': 0.0295735295625, 'fluid ounce': 0.0295735295625, 'fluid ounces': 0.0295735295625,
    'tbsp': 0.01478676478125, 'tablespoon': 0.01478676478125, 'tablespoons': 0.01478676478125,
    'tsp': 0.00492892159375, 'teaspoon': 0.00492892159375, 'teaspoons': 0.00492892159375,
}

FLOW_RATE_UNITS = {
    'l/s': 1.0, 'lps': 1.0, 'liter/s': 1.0, 'liters/s': 1.0,
    'l/min': 1.0 / 60.0, 'lpm': 1.0 / 60.0,
    'gpm': 0.0630901964, 'gal/min': 0.0630901964, 'gallons/min': 0.0630901964,
}

SPEED_UNITS = {
    'm/s': 1.0, 'mps': 1.0,
    'km/s': 1000.0, 'kps': 1000.0,
    'km/h': 1.0 / 3.6, 'kph': 1.0 / 3.6, 'kmh': 1.0 / 3.6,
    'mph': 0.44704, 'mi/h': 0.44704,
    'knot': 0.514444444, 'knots': 0.514444444, 'kt': 0.514444444, 'kts': 0.514444444,
    'fps': 0.3048, 'ft/s': 0.3048,
    'mach': 343.0,
}

ACCELERATION_UNITS = {
    'm/s2': 1.0, 'm/s²': 1.0, 'mps2': 1.0,
    'ft/s2': 0.3048, 'ft/s²': 0.3048, 'fps2': 0.3048,
    'g0': 9.80665,
}

DATA_UNITS = {
    'bit': 1.0, 'bits': 1.0, 'b': 1.0, 'bps': 1.0, 'bit/s': 1.0,
    'nibble': 4.0, 'nibbles': 4.0,
    'byte': 8.0, 'bytes': 8.0, 'B': 8.0, 'Bps': 8.0, 'B/s': 8.0,
    'kb': 1e3, 'kilobit': 1e3, 'kilobits': 1e3, 'kbit': 1e3, 'kbps': 1e3, 'Kbps': 1e3,
    'kB': 1e3 * 8, 'kilobyte': 1e3 * 8, 'kilobytes': 1e3 * 8, 'KB': 1e3 * 8, 'KB/s': 1e3 * 8, 'kB/s': 1e3 * 8,
    'mb': 1e6, 'megabit': 1e6, 'megabits': 1e6, 'mbit': 1e6, 'Mbps': 1e6, 'mbps': 1e6,
    'MB': 1e6 * 8, 'megabyte': 1e6 * 8, 'megabytes': 1e6 * 8, 'MB/s': 1e6 * 8,
    'gb': 1e9, 'gigabit': 1e9, 'gigabits': 1e9, 'gbit': 1e9, 'Gbps': 1e9, 'gbps': 1e9,
    'GB': 1e9 * 8, 'gigabyte': 1e9 * 8, 'gigabytes': 1e9 * 8, 'GB/s': 1e9 * 8,
    'tb': 1e12, 'terabit': 1e12, 'terabits': 1e12, 'tbit': 1e12, 'Tbps': 1e12, 'tbps': 1e12,
    'TB': 1e12 * 8, 'terabyte': 1e12 * 8, 'terabytes': 1e12 * 8, 'TB/s': 1e12 * 8,
    'pb': 1e15, 'petabit': 1e15, 'pbit': 1e15, 'Pbps': 1e15, 'pbps': 1e15,
    'PB': 1e15 * 8, 'petabyte': 1e15 * 8, 'petabytes': 1e15 * 8, 'PB/s': 1e15 * 8,
    'kib': 1024.0 * 8, 'kibibyte': 1024.0 * 8, 'kibibytes': 1024.0 * 8, 'KiB': 1024.0 * 8,
    'mib': 1048576.0 * 8, 'mebibyte': 1048576.0 * 8, 'mebibytes': 1048576.0 * 8, 'MiB': 1048576.0 * 8,
    'gib': 1073741824.0 * 8, 'gibibyte': 1073741824.0 * 8, 'gibibytes': 1073741824.0 * 8, 'GiB': 1073741824.0 * 8,
    'tib': 1099511627776.0 * 8, 'tebibyte': 1099511627776.0 * 8, 'tebibytes': 1099511627776.0 * 8, 'TiB': 1099511627776.0 * 8,
}

TIME_UNITS = {
    'ns': 1e-9, 'nanosecond': 1e-9, 'nanoseconds': 1e-9,
    'us': 1e-6, 'μs': 1e-6, 'microsecond': 1e-6, 'microseconds': 1e-6,
    'ms': 0.001, 'millisecond': 0.001, 'milliseconds': 0.001,
    's': 1.0, 'sec': 1.0, 'secs': 1.0, 'second': 1.0, 'seconds': 1.0,
    'min': 60.0, 'mins': 60.0, 'minute': 60.0, 'minutes': 60.0,
    'h': 3600.0, 'hr': 3600.0, 'hrs': 3600.0, 'hour': 3600.0, 'hours': 3600.0,
    'd': 86400.0, 'day': 86400.0, 'days': 86400.0,
    'week': 604800.0, 'weeks': 604800.0, 'wk': 604800.0, 'wks': 604800.0,
    'fortnight': 1209600.0, 'fortnights': 1209600.0,
    'month': 2592000.0, 'months': 2592000.0,
    'year': 31536000.0, 'years': 31536000.0, 'yr': 31536000.0, 'yrs': 31536000.0,
}

ENERGY_UNITS = {
    'j': 1.0, 'joule': 1.0, 'joules': 1.0,
    'kj': 1000.0, 'kilojoule': 1000.0, 'kilojoules': 1000.0,
    'mj': 1e6, 'megajoule': 1e6, 'megajoules': 1e6,
    'cal': 4.184, 'calorie': 4.184, 'calories': 4.184,
    'kcal': 4184.0, 'kilocalorie': 4184.0, 'kilocalories': 4184.0,
    'wh': 3600.0, 'watt-hour': 3600.0, 'watt hour': 3600.0,
    'kwh': 3.6e6, 'kilowatt-hour': 3.6e6, 'kilowatt hour': 3.6e6,
    'btu': 1055.05585, 'ev': 1.602176634e-19,
}

POWER_UNITS = {
    'w': 1.0, 'watt': 1.0, 'watts': 1.0,
    'kw': 1000.0, 'kilowatt': 1000.0, 'kilowatts': 1000.0,
    'mw': 1e6, 'megawatt': 1e6, 'megawatts': 1e6,
    'hp': 745.699872, 'horsepower': 745.699872,
}

PRESSURE_UNITS = {
    'pa': 1.0, 'pascal': 1.0, 'pascals': 1.0,
    'kpa': 1000.0, 'kilopascal': 1000.0, 'kilopascals': 1000.0,
    'mpa': 1e6, 'megapascal': 1e6, 'megapascals': 1e6,
    'bar': 1e5, 'bars': 1e5, 'mbar': 100.0,
    'psi': 6894.757293, 'atm': 101325.0, 'torr': 133.322368, 'mmhg': 133.322387,
}

FORCE_UNITS = {
    'n': 1.0, 'newton': 1.0, 'newtons': 1.0,
    'kn': 1000.0, 'kilonewton': 1000.0, 'kilonewtons': 1000.0,
    'lbf': 4.448221615,
}

ANGLE_UNITS = {
    'deg': 1.0, 'degree': 1.0, 'degrees': 1.0, '°': 1.0,
    'rad': 180.0 / math.pi, 'radian': 180.0 / math.pi, 'radians': 180.0 / math.pi,
    'grad': 0.9, 'gradian': 0.9, 'gradians': 0.9,
    'turn': 360.0, 'turns': 360.0,
}

CATEGORIES = [
    LENGTH_UNITS,
    AREA_UNITS,
    MASS_UNITS,
    VOLUME_UNITS,
    FLOW_RATE_UNITS,
    SPEED_UNITS,
    ACCELERATION_UNITS,
    DATA_UNITS,
    TIME_UNITS,
    ENERGY_UNITS,
    POWER_UNITS,
    PRESSURE_UNITS,
    FORCE_UNITS,
    ANGLE_UNITS,
]


def _lookup_unit(table: Dict[str, float], unit: str) -> Optional[float]:
    val = table.get(unit)
    if val is not None:
        return val
    return table.get(unit.lower())


def convert_linear_unit(val: float, src_u: str, tgt_u: str) -> Optional[float]:
    """Convert value between linear dimensions within the same category."""
    for table in CATEGORIES:
        src_factor = _lookup_unit(table, src_u)
        tgt_factor = _lookup_unit(table, tgt_u)
        if src_factor is not None and tgt_factor is not None:
            return (val * src_factor) / tgt_factor
    return None


# --- 2. Non-linear Conversions (Temperature, Pace, CSS, Sound/Note, Power) ---

def to_celsius(val: float, unit: str) -> Optional[float]:
    u = unit.lower()
    if u in ('c', 'celsius', '°c'):
        return val
    if u in ('f', 'fahrenheit', '°f'):
        return (val - 32.0) * (5.0 / 9.0)
    if u in ('k', 'kelvin'):
        return val - 273.15
    if u in ('rankine', 'r', '°r'):
        return (val - 491.67) * (5.0 / 9.0)
    return None


def from_celsius(c: float, unit: str) -> Optional[float]:
    u = unit.lower()
    if u in ('c', 'celsius', '°c'):
        return c
    if u in ('f', 'fahrenheit', '°f'):
        return (c * 9.0 / 5.0) + 32.0
    if u in ('k', 'kelvin'):
        return c + 273.15
    if u in ('rankine', 'r', '°r'):
        return (c + 273.15) * 1.8
    return None


def convert_temperature(val: float, src_u: str, tgt_u: str) -> Optional[float]:
    c = to_celsius(val, src_u)
    if c is not None:
        return from_celsius(c, tgt_u)
    return None


NOTE_SEMITONES = {
    'c': 0, 'c#': 1, 'db': 1, 'd': 2, 'd#': 3, 'eb': 3,
    'e': 4, 'f': 5, 'f#': 6, 'gb': 6, 'g': 7, 'g#': 8,
    'ab': 8, 'a': 9, 'a#': 10, 'bb': 10, 'b': 11,
}
NOTE_RE = re.compile(r'^([a-gA-G][#b]?)(-?\d+)$')


def note_to_hz(note_str: str) -> Optional[float]:
    m = NOTE_RE.match(note_str.strip())
    if not m:
        return None
    name = m.group(1).lower()
    octave = int(m.group(2))
    semitone = NOTE_SEMITONES.get(name)
    if semitone is None:
        return None
    midi = (octave + 1) * 12 + semitone
    return 440.0 * (2.0 ** ((midi - 69) / 12.0))


def dbm_to_watts(dbm: float) -> float:
    return (10.0 ** (dbm / 10.0)) / 1000.0


HEIGHT_RE = re.compile(r"^(\d+)\s*(?:'|′|ft|feet)\s*(\d+(?:\.\d+)?)\s*(?:\"|″|in|inches)?$", re.I)

# --- 3. Physics Constants & Chemistry Atomic Weights ---

PHYSICS_CONSTANTS: Dict[str, Tuple[float, str, Dict[str, float], str]] = {
    'speed of light': (299792458.0, 'm/s', SPEED_UNITS, 'Speed of light in vacuum (c)'),
    'c': (299792458.0, 'm/s', SPEED_UNITS, 'Speed of light in vacuum (c)'),
    'speed of sound': (343.0, 'm/s', SPEED_UNITS, 'Speed of sound in dry air at 20°C'),
    'gravity': (9.80665, 'm/s²', ACCELERATION_UNITS, 'Standard gravity (g)'),
    'standard gravity': (9.80665, 'm/s²', ACCELERATION_UNITS, 'Standard gravity (g)'),
    'planck constant': (6.62607015e-34, 'J·s', {}, 'Planck constant (h)'),
    'avogadro constant': (6.02214076e23, 'mol⁻¹', {}, 'Avogadro constant (N_A)'),
    'boltzmann constant': (1.380649e-23, 'J/K', {}, 'Boltzmann constant (k_B)'),
    'gravitational constant': (6.67430e-11, 'm³/(kg·s²)', {}, 'Newtonian constant of gravitation (G)'),
    'elementary charge': (1.602176634e-19, 'C', {}, 'Elementary charge (e)'),
}

ATOMIC_WEIGHTS: Dict[str, float] = {
    'H': 1.008, 'He': 4.0026, 'Li': 6.94, 'Be': 9.0122, 'B': 10.81, 'C': 12.011,
    'N': 14.007, 'O': 15.999, 'F': 18.998, 'Ne': 20.180, 'Na': 22.990, 'Mg': 24.305,
    'Al': 26.982, 'Si': 28.085, 'P': 30.974, 'S': 32.06, 'Cl': 35.45, 'Ar': 39.948,
    'K': 39.098, 'Ca': 40.078, 'Sc': 44.956, 'Ti': 47.867, 'V': 50.942, 'Cr': 51.996,
    'Mn': 54.938, 'Fe': 55.845, 'Co': 58.933, 'Ni': 58.693, 'Cu': 63.546, 'Zn': 65.38,
    'Ga': 69.723, 'Ge': 72.630, 'As': 74.922, 'Se': 78.971, 'Br': 79.904, 'Kr': 83.798,
    'Rb': 85.468, 'Sr': 87.62, 'Y': 88.906, 'Zr': 91.224, 'Nb': 92.906, 'Mo': 95.95,
    'Ag': 107.87, 'Cd': 112.41, 'In': 114.82, 'Sn': 118.71, 'Sb': 121.76, 'Te': 127.60,
    'I': 126.90, 'Xe': 131.29, 'Cs': 132.91, 'Ba': 137.33, 'Pt': 195.08, 'Au': 196.97,
    'Hg': 200.59, 'Pb': 207.2, 'U': 238.03,
}


def compute_molar_mass(formula: str) -> Optional[float]:
    """Compute molar mass (g/mol) for chemical formulas like C6H12O6, H2O, Ca(OH)2."""
    tokens = re.findall(r'([A-Z][a-z]?|\(|\)|\d+)', formula.strip())
    if not tokens or ''.join(tokens) != formula.strip():
        return None
    stack = [0.0]
    i = 0
    while i < len(tokens):
        tok = tokens[i]
        if tok == '(':
            stack.append(0.0)
            i += 1
        elif tok == ')':
            if len(stack) < 2:
                return None
            grp = stack.pop()
            mult = 1
            if i + 1 < len(tokens) and tokens[i + 1].isdigit():
                mult = int(tokens[i + 1])
                i += 1
            stack[-1] += grp * mult
            i += 1
        elif tok in ATOMIC_WEIGHTS:
            w = ATOMIC_WEIGHTS[tok]
            mult = 1
            if i + 1 < len(tokens) and tokens[i + 1].isdigit():
                mult = int(tokens[i + 1])
                i += 1
            stack[-1] += w * mult
            i += 1
        else:
            return None
    if len(stack) != 1 or stack[0] <= 0:
        return None
    return stack[0]


DEFAULT_CSS_BASE_PX = 16.0


def set_css_base_px(px: float) -> None:
    global DEFAULT_CSS_BASE_PX
    if px and px > 0:
        DEFAULT_CSS_BASE_PX = float(px)


class UnitsEngine:
    """Strategy class for physical unit, design PPI, pace, chemistry, and constant calculations."""

    CONV_PATTERN = re.compile(
        r'^(?P<expr>.+?)\s+(?:in|to|as)\s+(?P<target>[a-zA-Z0-9°μΩ%/\'\"²³\.\-]+(?:\s+[a-zA-Z0-9²³]+)*)$',
        re.I,
    )

    PPI_PATTERN = re.compile(
        r'^(?P<val>[+-]?\d+(?:\.\d+)?)\s*(?P<src>px|pt|in|inch|inches|cm|mm|m)\s+(?:in|to|as)\s+(?P<tgt>px|pt|in|inch|inches|cm|mm|m)\s+at\s+(?P<ppi>\d+(?:\.\d+)?)\s*(?:ppi|dpi)$',
        re.I,
    )

    REM_AT_PATTERN = re.compile(
        r'^(?P<val>[+-]?\d+(?:\.\d+)?)\s*(?P<src>rem|em|px)\s+(?:in|to|as)\s+(?P<tgt>rem|em|px)(?:\s+at\s+(?P<base>\d+(?:\.\d+)?)\s*px)?$',
        re.I,
    )

    TRANSFER_PATTERN = re.compile(
        r'^transfer\s+(?P<size>\d+(?:\.\d+)?\s*[a-zA-Z]+)\s+at\s+(?P<speed>\d+(?:\.\d+)?\s*[a-zA-Z/]+)$',
        re.I,
    )

    PACE_PATTERN = re.compile(
        r'^(?P<mins>\d+):(?P<secs>\d{2})\s*(?P<src>min/mile|mins/mile|min/mi|min/km|mins/km|min/k)\s+(?:in|to|as)\s+(?P<tgt>mph|kph|km/h|min/mile|min/mi|min/km)$',
        re.I,
    )

    MOLAR_PATTERN = re.compile(
        r'^(?:molar\s+mass|molecular\s+(?:weight|mass))\s+of\s+(?P<formula>[A-Za-z0-9\(\)]+)$',
        re.I,
    )

    CONST_PATTERN = re.compile(
        r'^(?P<name>speed\s+of\s+light|speed\s+of\s+sound|standard\s+gravity|gravity|planck\s+constant|avogadro\s+constant|boltzmann\s+constant|gravitational\s+constant|elementary\s+charge)(?:\s+(?:in|to|as)\s+(?P<tgt>[a-zA-Z0-9/\^²³\s]+))?$',
        re.I,
    )

    def can_handle(self, clean_query: str) -> bool:
        q = clean_query.strip()
        if (
            self.TRANSFER_PATTERN.match(q)
            or self.PACE_PATTERN.match(q)
            or self.PPI_PATTERN.match(q)
            or self.REM_AT_PATTERN.match(q)
            or self.MOLAR_PATTERN.match(q)
            or self.CONST_PATTERN.match(q)
        ):
            return True
        m = self.CONV_PATTERN.match(q)
        if m:
            tgt = m.group('target').strip().lower()
            if tgt in ('fraction', 'mixed', 'improper', 'rgb', 'rgba', 'hsl', 'hsla', 'oklch', 'hex', 'cmyk', 'binary', 'bin', 'oct', 'octal'):
                return False
            if re.match(r'^base\s+\d+$', tgt):
                return False
            return True
        return False

    def handle(
        self,
        clean_query: str,
        eval_numeric_fn: Callable[[str], Optional[float]],
    ) -> Optional[Tuple[str, str]]:
        q = clean_query.strip()

        # 0a. Chemistry molar mass: "molar mass of C6H12O6"
        m_mol = self.MOLAR_PATTERN.match(q)
        if m_mol:
            formula = m_mol.group('formula').strip()
            mm = compute_molar_mass(formula)
            if mm is not None:
                return f"{format_unit_val(mm)} g/mol", f"Molar mass of {formula}"

        # 0b. Physics constants: "speed of light in km/s", "gravity in ft/s2"
        m_const = self.CONST_PATTERN.match(q)
        if m_const:
            name = re.sub(r'\s+', ' ', m_const.group('name').strip().lower())
            tgt = (m_const.group('tgt') or '').strip()
            base_val, base_unit, table, desc = PHYSICS_CONSTANTS[name]
            if not tgt:
                return f"{format_unit_val(base_val)} {base_unit}", desc
            tgt_norm = tgt.lower().replace('^2', '2')
            if table:
                src_factor = _lookup_unit(table, base_unit.replace('²', '2'))
                tgt_factor = _lookup_unit(table, tgt_norm)
                if src_factor is not None and tgt_factor is not None:
                    res = (base_val * src_factor) / tgt_factor
                    return f"{format_unit_val(res)} {tgt}", desc

        # 0c. Design / PPI conversions: "2 inches in px at 72 ppi"
        m_ppi = self.PPI_PATTERN.match(q)
        if m_ppi:
            val = float(m_ppi.group('val'))
            src = m_ppi.group('src').lower()
            tgt = m_ppi.group('tgt').lower()
            ppi = float(m_ppi.group('ppi'))
            if ppi > 0:
                if src == 'px':
                    inches = val / ppi
                else:
                    src_f = _lookup_unit(LENGTH_UNITS, src)
                    inches = (val * src_f) / 0.0254 if src_f else 0.0
                if tgt == 'px':
                    res = inches * ppi
                    return f"{format_unit_val(res)} px", f"{val:g} {src} at {ppi:g} PPI"
                else:
                    tgt_f = _lookup_unit(LENGTH_UNITS, tgt)
                    if tgt_f:
                        res = (inches * 0.0254) / tgt_f
                        return f"{format_unit_val(res)} {tgt}", f"{val:g} {src} at {ppi:g} PPI"

        # 0d. CSS rem/px: "2rem in px", "32px in rem", "2rem in px at 18px"
        m_rem = self.REM_AT_PATTERN.match(q)
        if m_rem:
            val = float(m_rem.group('val'))
            src = m_rem.group('src').lower()
            tgt = m_rem.group('tgt').lower()
            base = float(m_rem.group('base')) if m_rem.group('base') else DEFAULT_CSS_BASE_PX
            if src in ('rem', 'em') and tgt == 'px':
                return f"{format_unit_val(val * base)} px", f"{val:g} {src} at {base:g}px"
            if src == 'px' and tgt in ('rem', 'em'):
                return f"{format_unit_val(val / base)} {tgt}", f"{val:g} px at {base:g}px"

        # 1. Data Transfer Estimation: "transfer 1 TB at 100 Mbps"
        m_trans = self.TRANSFER_PATTERN.match(q)
        if m_trans:
            size_str = m_trans.group('size').strip()
            speed_str = m_trans.group('speed').strip()
            m_s = re.match(r'^(\d+(?:\.\d+)?)\s*([a-zA-Z]+)$', size_str)
            m_sp = re.match(r'^(\d+(?:\.\d+)?)\s*([a-zA-Z/]+)$', speed_str)
            if m_s and m_sp:
                s_val, s_unit = float(m_s.group(1)), m_s.group(2)
                sp_val, sp_unit = float(m_sp.group(1)), m_sp.group(2)
                s_bits = s_val * (_lookup_unit(DATA_UNITS, s_unit) or 0.0)
                sp_bits_sec = sp_val * (_lookup_unit(DATA_UNITS, sp_unit) or 0.0)
                if s_bits > 0 and sp_bits_sec > 0:
                    total_seconds = s_bits / sp_bits_sec
                    exact = format_duration_seconds(total_seconds)
                    subtitle = f"{size_str} at {speed_str} ({total_seconds:,.1f} s)"
                    return exact, subtitle

        # 2. Running Pace Conversion: "5:00 min/km in km/h", "13:24 min/mile in mph"
        m_pace = self.PACE_PATTERN.match(q)
        if m_pace:
            mins = int(m_pace.group('mins'))
            secs = int(m_pace.group('secs'))
            src_u = m_pace.group('src').lower()
            target = m_pace.group('tgt').lower()
            pace_minutes = mins + (secs / 60.0)
            if pace_minutes > 0:
                is_km = src_u.endswith(('km', 'k'))
                kph = (60.0 / pace_minutes) if is_km else (60.0 / pace_minutes) * 1.609344
                mph = kph / 1.609344
                src_label = f"{mins}:{secs:02d} {'min/km' if is_km else 'min/mile'}"
                if target in ('kph', 'km/h'):
                    return f"{kph:.2f} km/h", src_label
                elif target == 'mph':
                    return f"{mph:.2f} mph", src_label
                elif target == 'min/km':
                    mk = 60.0 / kph
                    m_i, s_i = divmod(int(round(mk * 60)), 60)
                    return f"{m_i}:{s_i:02d} min/km", src_label
                elif target in ('min/mile', 'min/mi'):
                    mm = 60.0 / mph
                    m_i, s_i = divmod(int(round(mm * 60)), 60)
                    return f"{m_i}:{s_i:02d} min/mile", src_label

        # 3. Standard and Specialized Unit Conversions: "X in Y"
        m_conv = self.CONV_PATTERN.match(q)
        if not m_conv:
            return None

        expr_part = m_conv.group('expr').strip()
        target_unit = m_conv.group('target').strip()
        tgt_lower = target_unit.lower()

        # 3a. Height: 6′2″ to m or 6'2" to cm
        m_height = HEIGHT_RE.match(expr_part)
        if m_height:
            feet = float(m_height.group(1))
            inches = float(m_height.group(2))
            total_m = (feet * 0.3048) + (inches * 0.0254)
            tgt_f = _lookup_unit(LENGTH_UNITS, tgt_lower)
            if tgt_f:
                return f"{format_unit_val(total_m / tgt_f)} {target_unit}", f"{int(feet)}′{format_unit_val(inches)}″"

        # 3b. Musical Note to Frequency: "c4 to hz"
        if tgt_lower in ('hz', 'hertz'):
            hz = note_to_hz(expr_part)
            if hz is not None:
                return f"{hz:.2f} Hz", f"Note {expr_part.upper()}"

        # 3c. Decibels / Power: "30 dBm in watts" or "1 watt in dbm"
        m_dbm = re.match(r'^([+-]?\d+(?:\.\d+)?)\s*(?:dbm|dBm)$', expr_part)
        if m_dbm and tgt_lower in ('w', 'watt', 'watts'):
            val = float(m_dbm.group(1))
            watts = dbm_to_watts(val)
            return f"{format_unit_val(watts)} W", f"{val:g} dBm"

        # 3d. Standard linear & temperature conversions: "<expr> <source_unit> in <target_unit>"
        m_val_unit = re.match(
            r'^(?P<val>[+-]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?(?:[kmbtKMBT](?=\s))?)\s*(?P<unit>[a-zA-Z°μΩ%/\'\"²³]+(?:\s+[a-zA-Z0-9²³]+)*)$',
            expr_part,
        )
        if m_val_unit:
            val = eval_numeric_fn(m_val_unit.group('val'))
            if val is None:
                return None
            src_unit = m_val_unit.group('unit').strip()

            temp_res = convert_temperature(val, src_unit, target_unit)
            if temp_res is not None:
                return f"{format_unit_val(temp_res)} °{target_unit.upper().lstrip('°')}", f"{val:g} {src_unit}"

            lin_res = convert_linear_unit(val, src_unit, target_unit)
            if lin_res is not None:
                return f"{format_unit_val(lin_res)} {target_unit}", f"{val:g} {src_unit}"

        return None
