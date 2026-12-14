"""POST the MMLB-01 Table 1 crop to the runtime's /rag/table_cells (as layout_service does) and print every row."""
import base64, json, sys, requests
blob = open(sys.argv[1], 'rb').read()
r = requests.post('http://127.0.0.1:8010/rag/table_cells', json=dict(image_base64=base64.b64encode(blob).decode(),
                  source_cells=[dict(row=1, column=6, text='')]), timeout=3600)
print(r.status_code)
out = r.json()
json.dump(out, open(sys.argv[1]+'.result.json', 'w', encoding='utf-8'), ensure_ascii=False)
if r.status_code != 200:
    print(out); sys.exit()
rv = out['table_structure_review']
print('rows', len(out['table_rows']), rv.get('row_origin'), rv.get('structure_warnings'), rv.get('alignment_issues'))
for row in out['table_rows']:
    print(row)
