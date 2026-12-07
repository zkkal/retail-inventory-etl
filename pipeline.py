"""Repeatable snapshot ETL for synthetic ERP-style data."""
import argparse
import json
import re
import sqlite3
from pathlib import Path
from datetime import datetime
import pandas as pd

ROOT = Path(__file__).resolve().parent

def sku(value):
    return re.sub(r'[^A-Z0-9]', '', str(value).upper())

def date(value):
    for fmt in ('%Y-%m-%d', '%m/%d/%Y'):
        try:
            return datetime.strptime(str(value), fmt).date().isoformat()
        except ValueError:
            pass
    raise ValueError('invalid date')

def integer(value, minimum=0):
    n = float(value)
    if not n.is_integer() or n < minimum:
        raise ValueError('invalid integer quantity')
    return int(n)

def transform(data):
    issues, products, inventory, orders = [], {}, {}, {}
    def read(name):
        path = data / name
        df = (pd.read_excel(path, dtype=str) if path.suffix == '.xlsx' else pd.read_csv(path, dtype=str)).fillna('')
        return enumerate(df.to_dict('records'), 2)
    def add(target,key,record):
        if key in target:
            if target[key][:-2] == record[:-2]:
                raise ValueError('duplicate record')
            # Conflicting records are unsafe to resolve without a business rule.
            raise RuntimeError(f'conflicting business key: {key}')
        target[key] = record
    def process(name, handler):
        for row, raw in read(name):
            try:
                handler(raw, (name,row))
            except (ValueError, KeyError, OverflowError) as exc:
                issues.append({'source_file':name,'source_row':row,'reason':str(exc),'raw_record':json.dumps(raw)})
    def product(r, src):
        k=sku(r['sku']); cost=float(r['unit_cost'])
        if not k or not r['name'].strip() or not 0 <= cost < 1e10: raise ValueError('invalid product')
        add(products,k,(k,r['name'].strip(),integer(r['units_per_case'],1),integer(r['reorder_point']),cost,*src))
    def common(r, minimum):
        k=sku(r['sku']); site=r['site'].strip().upper()
        if k not in products: raise ValueError('unknown SKU')
        if not site: raise ValueError('missing site')
        uom=r['uom'].strip().upper()
        if uom not in ('EA','CASE'): raise ValueError('unsupported unit')
        units=integer(r['quantity'],minimum)*(products[k][2] if uom=='CASE' else 1)
        return k,site,units
    def stock(r,src):
        k,s,u=common(r,0); d=date(r['snapshot_date'])
        add(inventory,(k,s,d),(k,s,d,u,*src))
    def order(r,src):
        k,s,u=common(r,1); d=date(r['order_date']); key=(r['order_id'].strip(),r['line_id'].strip())
        if not all(key): raise ValueError('missing order key')
        add(orders,key,(*key,k,s,d,u,*src))
    process('products.csv',product); process('inventory.xlsx',stock); process('orders.csv',order)
    sites=sorted({(r[1],) for r in inventory.values()} | {(r[3],) for r in orders.values()})
    return {'products':list(products.values()),'sites':sites,'inventory':list(inventory.values()),'orders':list(orders.values())},issues

def run(data, output, engine):
    tables,issues=transform(data)
    output.mkdir(parents=True,exist_ok=True)
    if engine=='duckdb':
        import duckdb
        connect=duckdb.connect
    else:
        connect=sqlite3.connect
    path=output/('inventory.duckdb' if engine=='duckdb' else 'inventory.sqlite')
    temp=path.with_suffix('.tmp'); temp.unlink(missing_ok=True)
    con=connect(str(temp))
    try:
        if engine=='sqlite': con.execute('PRAGMA foreign_keys=ON')
        for statement in (ROOT/'sql/schema.sql').read_text().split(';'):
            if statement.strip(): con.execute(statement)
        for table,rows in tables.items():
            if rows: con.executemany(f'INSERT INTO {table} VALUES ({",".join("?" for _ in rows[0])})',rows)
        query=(ROOT/'sql/stock_risk.sql').read_text()
        if engine=='sqlite': query=query.replace("CAST('2026-11-01' AS DATE)","'2026-11-01'")
        result=con.execute(query); columns=[c[0] for c in result.description]
        report=pd.DataFrame(result.fetchall(),columns=columns)
        con.commit()
    finally:
        con.close()
    temp.replace(path)
    report.to_csv(output/'stock_risk.csv',index=False)
    pd.DataFrame(issues,columns=['source_file','source_row','reason','raw_record']).to_csv(output/'data_quality.csv',index=False)
    summary={'engine':engine,'loaded':{k:len(v) for k,v in tables.items()},'rejected_rows':len(issues)}
    (output/'run_summary.json').write_text(json.dumps(summary,indent=2))
    print(json.dumps(summary,indent=2)); print(report.to_string(index=False))
    return summary

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--engine',choices=['duckdb','sqlite'],default='duckdb')
    parser.add_argument('--data',type=Path,default=ROOT/'data')
    parser.add_argument('--output',type=Path,default=ROOT/'output')
    args=parser.parse_args(); run(args.data,args.output,args.engine)
