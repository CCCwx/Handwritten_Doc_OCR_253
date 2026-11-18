"""Export the reviewed eight-slide presentation and its English rehearsal script."""
import json
from pathlib import Path
import re
import textwrap

from pypdf import PdfReader
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader

ROOT=Path(__file__).resolve().parents[2]
OUT=Path(__file__).resolve().parent
BUILD=ROOT/'.tmp/project-update-8min'
slides=json.loads((BUILD/'slides.json').read_text(encoding='utf-8'))
talk=json.loads((OUT/'talk.json').read_text(encoding='utf-8'))
assert len(slides)==len(talk)==8
assert sum(row['seconds'] for row in talk)==480
pdf=OUT/'Project_Update_8min_20261117.pdf'
c=canvas.Canvas(str(pdf),pagesize=(960,540),pageCompression=1)
c.setTitle('Modular Restoration - Eight-Minute Project Update')
c.setAuthor('Qianli Ma, Wuxi Chen, Charles Zhang')
c.setSubject('ECE 253, eight slides, deblurring and shadow removal, November 17, 2026')
for index,slide in enumerate(slides,1):
    c.drawImage(ImageReader(str(BUILD/'render'/f'slide-{index:02}.png')),0,0,960,540)
    c.bookmarkPage(f'slide-{index}')
    c.addOutlineEntry(slide['title'],f'slide-{index}',level=0)
    content=[row['text'] for row in slide['text']]
    for table in slide['tables']:
        content.extend('  '.join(map(str,row)) for row in table)
    for chart in slide['charts']:
        content.extend(f'{label}: {100*value:.2f}%' for label,value in zip(chart['labels'],chart['values']))
    layer=c.beginText(10,530)
    layer.setFont('Helvetica',5)
    layer.setTextRenderMode(3)
    layer.setLeading(5)
    for paragraph in content:
        for line in paragraph.splitlines():
            for wrapped in textwrap.wrap(line,width=180) or ['']:
                layer.textLine(wrapped)
    c.drawText(layer)
    c.showPage()
c.save()
reader=PdfReader(pdf)
assert len(reader.pages)==8
all_text='\n'.join(page.extract_text() or '' for page in reader.pages)
assert not any('\u4e00'<=ch<='\u9fff' for ch in all_text)
for required in ['Modular Restoration','40.07%','32.18%','21.72%','2.05%','2.24%','HCCD','IAM','November 20, 2026']:
    assert required in all_text,required

def clock(seconds):
    return f'{seconds//60}:{seconds%60:02}'

words=sum(len(re.findall(r'\b[\w-]+\b',row['script'])) for row in talk)
notes=['# English Rehearsal Script and Timing', '',
       'Target duration: **8:00**. Allowed range: **7:45-8:15**. Exactly eight slides, with no appendix.', '',
       f'The spoken script contains approximately **{words} words**. At 120 words per minute, speech takes about 7:24, leaving about 36 seconds for pauses, slide changes and speaker handoffs. Use a stopwatch in a full-team rehearsal. The plan does not guarantee the actual speaking duration.', '',
       'Team name: **Modular Restoration**, derived from the proposal title. Team members: Qianli Ma, Wuxi Chen, Charles Zhang.', '',
       '## Timing and participation', '',
       '| Slide | Topic | Speaker | Duration | Cumulative time |',
       '|---|---|---|---:|---|']
elapsed=0
for row in talk:
    notes.append(f"| {row['slide']} | {row['title']} | {row['speaker']} | {clock(row['seconds'])} | {clock(elapsed)}-{clock(elapsed+row['seconds'])} |")
    elapsed+=row['seconds']
notes.extend(['', 'Charles Zhang: 3:00. Qianli Ma: 2:30. Wuxi Chen: 2:30. Handoffs and pauses are included in each segment.', '',
              '## Spoken script'])
elapsed=0
for row in talk:
    notes.extend(['',f"### Slide {row['slide']}: {row['title']}",'',
                  f"**{row['speaker']} - {clock(elapsed)} to {clock(elapsed+row['seconds'])}**",'',row['script']])
    elapsed+=row['seconds']
notes.extend(['','## Presentation-day checklist','',
              '- All members attend the entire presentation session.',
              '- Confirm the team presentation order and be ready when called.',
              '- Rehearse together and finish within 15 seconds of eight minutes.',
              '- Submit the presentation by midnight on November 20, 2026.',
              '- Confirm the upload destination and any platform-specific deadline display before submitting.',
              '', '## Accuracy reminders', '',
              '- HCCD and IAM evaluation is planned, not completed. Pretrained model weights do not count as dataset evaluation.',
              '- The two original pilots reuse p03. Captures and synthetic variants do not create independent pages.',
              '- The camera and phone shadow experiments use separate tuning and should not be pooled into one score.',
              '- The combined restoration pipeline, geometry and routing remain future work.',
              '- These slides and notes use saved experiments, without new restoration, OCR or training runs.', ''])
(OUT/'speaker_notes.md').write_text('\n'.join(notes),encoding='utf-8')
print(json.dumps({'pdf':str(pdf),'pages':8,'planned_seconds':elapsed,'spoken_words':words,'bytes':pdf.stat().st_size},indent=2))
