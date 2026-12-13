"""Lettura, calcolo e presentazione degli indicatori di produzione."""

import csv
from collections import defaultdict
from datetime import datetime
from math import isfinite
from typing import NamedTuple


INPUT_FIELDS = ["timestamp", "machine", "pieces", "defects", "cycle_time", "status"]
REPORT_FIELDS = ["machine", "pieces", "defects", "defect_rate", "average_cycle_time", "downtime_period"]


class Reading(NamedTuple):
    timestamp: datetime
    machine: str
    pieces: int
    defects: int
    cycle_time: float
    status: str


def parse_reading(fields):
    """Converte una rilevazione o spiega perché non può essere utilizzata."""
    if len(fields) != len(INPUT_FIELDS):
        raise ValueError(f"attesi 6 campi, trovati {len(fields)}")
    timestamp, machine, pieces, defects, cycle_time, status = (s.strip() for s in fields)
    try:
        timestamp = datetime.strptime(timestamp, "%Y-%m-%d %H:%M")
    except ValueError:
        raise ValueError("data o ora non valida") from None
    if not machine:
        raise ValueError("macchina mancante")
    try:
        pieces, defects = int(pieces), int(defects)
    except ValueError:
        raise ValueError("pezzi e difetti devono essere interi") from None
    if pieces < 0 or defects < 0:
        raise ValueError("conteggio negativo")
    if defects > pieces:
        raise ValueError("difetti superiori ai pezzi prodotti")
    try:
        cycle_time = float(cycle_time)
    except ValueError:
        raise ValueError("tempo ciclo non numerico") from None
    if not isfinite(cycle_time) or cycle_time < 0:
        raise ValueError("tempo ciclo negativo o non finito")
    if status not in {"RUNNING", "STOPPED"}:
        raise ValueError("stato macchina non riconosciuto")
    return Reading(timestamp, machine, pieces, defects, cycle_time, status)


def load_valid_rows(file, on_reject=None):
    """Una lettura per macchina e minuto. Conserva la prima riga valida."""
    valid = []
    seen = set()
    with open(file, encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, delimiter=";", strict=True)
        if next(reader, None) != INPUT_FIELDS:
            raise ValueError("intestazione attesa: " + ";".join(INPUT_FIELDS))
        for fields in reader:
            try:
                reading = parse_reading(fields)
                key = (reading.machine, reading.timestamp)
                if key in seen:
                    raise ValueError("macchina e orario già presenti")
            except ValueError as error:
                if on_reject is not None:
                    on_reject(reader.line_num, str(error))
                continue
            seen.add(key)
            valid.append(reading)
    return valid


def machines_analyzer(readings):
    """Aggrega i conteggi e individua le sequenze di fermo osservate."""
    groups = defaultdict(list)
    for reading in readings:
        groups[reading.machine].append(reading)

    machines = {}
    for machine, rows in groups.items():
        pieces = sum(row.pieces for row in rows)
        defects = sum(row.defects for row in rows)
        cycles = [row.cycle_time for row in rows if row.status == "RUNNING"]

        stops = 0
        was_stopped = False
        for row in sorted(rows, key=lambda r: r.timestamp):
            stopped = row.status == "STOPPED"
            if stopped and not was_stopped:
                stops += 1
            was_stopped = stopped

        machines[machine] = {
            "pieces": pieces,
            "defects": defects,
            # Nessun pezzo osservato significa denominatore assente, non qualità perfetta.
            "defect_rate": defects / pieces * 100 if pieces else None,
            "cycle_time": sum(cycles),
            "cycles": len(cycles),
            "stop": stops,
        }
    return machines


def report_rows(analysis):
    """Usa le stesse unità, precisione e regole per terminale e file."""
    for machine, data in analysis.items():
        rate = data["defect_rate"]
        cycles = data["cycles"]
        average = data["cycle_time"] / cycles if cycles else None
        yield {
            "machine": machine,
            "pieces": data["pieces"],
            "defects": data["defects"],
            "defect_rate": f"{rate:.2f}%" if rate is not None else "N/A",
            "average_cycle_time": f"{average:.2f}s" if average is not None else "N/A",
            "downtime_period": data["stop"],
        }


def result(analysis):
    print(f"{'Macchina':<10} {'Pezzi':>8} {'Difetti':>8} {'Scarti':>9} {'Ciclo medio':>12} {'Fermi':>7}")
    for row in report_rows(analysis):
        print("{machine:<10} {pieces:>8} {defects:>8} {defect_rate:>9} "
              "{average_cycle_time:>12} {downtime_period:>7}".format(**row))


def save_report(analysis, filename):
    with open(filename, "w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=REPORT_FIELDS, delimiter=";", lineterminator="\n")
        writer.writeheader()
        writer.writerows(report_rows(analysis))
