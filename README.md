# Manufacturing Data Analyzer

Analizzatore Python di dati produttivi simulati. Controlla le rilevazioni, raggruppa i dati per macchina e genera lo stesso report nel terminale e in un file CSV. Usa solo la libreria standard. Verificato con Python 3.12 e 3.13.

## Esecuzione

Dalla directory del progetto, per elaborare `production.csv` e rigenerare `result.csv`.

```sh
python main.py
```

Questi comandi consentono di scegliere i percorsi, conservare le segnalazioni e lanciare i test.

```sh
python main.py production.csv -o report.csv 2> esclusioni.txt
python -m unittest -v
```

Il report di destinazione viene riscritto se i dati sono validi. L'input e l'output devono essere file distinti. Un'intestazione diversa, un errore di sintassi CSV o l'assenza di righe valide interrompono l'elaborazione prima della scrittura.

## Come leggere un risultato

Nel [campione](production.csv) ci sono 38 rilevazioni. Le 29 valide descrivono 6 macchine, 2.839 pezzi e 100 difetti. Il terminale segnala il numero di riga e il motivo delle 9 esclusioni. Per esempio la riga 29 riporta 120 difetti su 100 pezzi. Il modello del dataset ammette al massimo uno scarto per pezzo.

| Caso | Pezzi | Difetti | Tasso di scarto |
|---|---:|---:|---:|
| M03 nel campione | 945 | 55 | 5,82% |
| M05 nel campione | 0 | 0 | N/A |
| Esempio di controllo nei test | 100 | 0 | 0,00% |

Per M05 non c'è produzione da valutare. Per la macchina di controllo sono stati osservati cento pezzi senza scarti. Questa differenza è verificata dai [test](test_analyzer.py). Il [report completo](result.csv) è riproducibile con il primo comando.

## Formato e ipotesi

File UTF-8 con separatore `;`, intestazione obbligatoria e orario al minuto. Ogni riga rappresenta un intervallo osservato, con conteggi del singolo intervallo.

```text
timestamp;machine;pieces;defects;cycle_time;status
2026-09-10 08:00;M01;120;3;42.5;RUNNING
2026-09-10 09:00;M01;0;0;0;STOPPED
```

- Per ogni coppia macchina e orario viene mantenuta la prima lettura valida e segnalata ogni ripetizione. Questa ipotesi va rivista per sorgenti con più registrazioni al minuto.
- Il tasso è la somma dei difetti divisa per la somma dei pezzi, moltiplicata per 100. Si arrotonda solo in fase di presentazione.
- Il tempo ciclo è la media aritmetica dei valori in secondi delle sole righe RUNNING. Ogni rilevazione ha lo stesso peso. Senza rilevazioni RUNNING il risultato è N/A.
- La colonna storica `downtime_period` conta sequenze di STOPPED dopo aver ordinato per macchina e orario. Due letture consecutive STOPPED contano una volta. Si include anche un fermo già presente alla prima osservazione. In assenza di letture intermedie non si possono dedurre ripartenze o durate.
- Le righe con data, macchina, valori numerici, stato o numero di colonne non validi vengono escluse. Le righe valide sono ordinate in memoria per macchina per ricostruire i fermi.

## Struttura

`main.py` gestisce argomenti ed errori. In `analyzer.py`, `parse_reading` e `load_valid_rows` controllano i dati, `machines_analyzer` calcola i valori numerici e `report_rows` li formatta una volta per entrambe le destinazioni.
