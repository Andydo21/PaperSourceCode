"""Re-send one saved page render to the runtime /rag/extract_page and print the status and error body.
Usage: python page_http_error.py PAGE.png [SHARP.png]"""
import base64,sys,requests
data=dict(image_base64=base64.b64encode(open(sys.argv[1],'rb').read()).decode())
if len(sys.argv)>2:data['high_resolution_image_base64']=base64.b64encode(open(sys.argv[2],'rb').read()).decode()
r=requests.post('http://127.0.0.1:8010/rag/extract_page',json=data,timeout=(5,900))
print(r.status_code,r.text[:2000] if r.status_code!=200 else len(r.json().get('layout',[])))
