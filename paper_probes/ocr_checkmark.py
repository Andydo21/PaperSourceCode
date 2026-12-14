"""What Surya returns for a lone ✓ / ✗ / — crop (runtime python, llama-server on 8011 up)."""
import os, sys
sys.path.insert(0, os.getcwd())
from PIL import Image, ImageOps
from extraction.services import surya_inference_service as s
from surya.inference.schema import BatchInputItem
img = Image.open('media/extracted_images/crop_doccontract_run_222_p6_b66.png').convert('RGB')
print('size', img.size)
crops = {'check alone3x': (706, 97, 740, 115), 'check cell3x': (690, 97, 760, 115), 'dash RR': (0, 0, 1, 1)}
pred = s.create_surya_predictor(); pred.manager.begin_page()
for name, box in crops.items():
    crop = ImageOps.expand(img.crop(box), border=8, fill='white'); crop = crop.resize((crop.width*3, crop.height*3), Image.Resampling.LANCZOS)
    r = pred.manager.generate([BatchInputItem(image=s.frame_text_crop(crop), prompt_type='block', max_tokens=64,
                                             metadata=dict(table_cell_ocr=True, table_cell_deadline=10**12))])[0]
    print(name, 'raw=', repr(r.raw), 'text=', repr(s._html_text(r.raw or '')), 'error=', r.error)
    crop.save(f'../paper_journal/probes/mark_{name.split()[0]}_{name.split()[1]}.png')
