# English Rehearsal Script and Timing

Target duration: **8:00**. Allowed range: **7:45-8:15**. Exactly eight slides, with no appendix.

The spoken script contains approximately **887 words**. At 120 words per minute, speech takes about 7:24, leaving about 36 seconds for pauses, slide changes and speaker handoffs. Use a stopwatch in a full-team rehearsal. The plan does not guarantee the actual speaking duration.

Team name: **Modular Restoration**, derived from the proposal title. Team members: Qianli Ma, Wuxi Chen, Charles Zhang.

## Timing and participation

| Slide | Topic | Speaker | Duration | Cumulative time |
|---|---|---|---:|---|
| 1 | Project title and team | Charles Zhang | 0:20 | 0:00-0:20 |
| 2 | Objective and evaluation metrics | Charles Zhang | 1:05 | 0:20-1:25 |
| 3 | Artifact 1: Blur | Qianli Ma | 1:15 | 1:25-2:40 |
| 4 | Artifact 2: Shadow | Wuxi Chen | 1:15 | 2:40-3:55 |
| 5 | Dataset | Charles Zhang | 1:05 | 3:55-5:00 |
| 6 | Preliminary results: Blur | Qianli Ma | 1:15 | 5:00-6:15 |
| 7 | Preliminary results: Shadow | Wuxi Chen | 1:15 | 6:15-7:30 |
| 8 | Next steps | Charles Zhang | 0:30 | 7:30-8:00 |

Charles Zhang: 3:00. Qianli Ma: 2:30. Wuxi Chen: 2:30. Handoffs and pauses are included in each segment.

## Spoken script

### Slide 1: Project title and team

**Charles Zhang - 0:00 to 0:20**

Hello, we are Team Modular Restoration: Qianli Ma, Wuxi Chen, and Charles Zhang. Our project studies document restoration for handwritten text recognition. Today we report our progress on blur and shadow removal.

### Slide 2: Objective and evaluation metrics

**Charles Zhang - 0:20 to 1:25**

Our objective is to improve recognition of photographed handwriting by restoring the image before a fixed OCR model. We compare the original input, conventional baselines, our modified conventional methods, and pretrained DocRes. The diagram shows the evaluation path. Every method receives the same input and the same reviewed text-line boxes, and TrOCR keeps its weights and decoding settings fixed. Our main metrics are character error rate and word error rate. We sum editing errors across lines and divide by the reference counts, so lower values are better. PSNR and SSIM provide secondary image-quality measurements on aligned synthetic pairs. We do not report these pixel metrics for unregistered shadow photographs. Current results evaluate the modules separately. Testing the complete pipeline remains future work.

### Slide 3: Artifact 1: Blur

**Qianli Ma - 1:25 to 2:40**

Blur comes from defocus or camera motion. In handwriting, it merges thin strokes and closes small gaps, which makes letters difficult to distinguish. The two crops show our clear reference and a defocused capture. Our conventional baselines are Richardson-Lucy, abbreviated RL, and Wiener deconvolution with a fixed Gaussian blur kernel. These approaches are sensitive to kernel mismatch and can amplify noise or produce ringing. Our modification estimates the blur type and kernel from the image, then combines RL with total-variation regularization and residual-based stopping. We also use overlapping tiles to handle local blur variation. We calibrate these choices on our own tuning pages. The AI comparison uses pretrained DocRes deblurring with overlapping tiles to fit memory. We do not fine-tune its weights. The key question is whether these changes reduce recognition errors, rather than simply making the page look sharper.

### Slide 4: Artifact 2: Shadow

**Wuxi Chen - 2:40 to 3:55**

Shadows create uneven illumination across the page. Text inside a dark area loses contrast, while a sharp shadow boundary can look like an extra stroke. The photographs show a real shadow capture and the fixed-window correction. Our conventional method estimates the paper background using morphological closing and Gaussian smoothing, then normalizes the input against that background. A fixed window may fail when handwriting scale or the shadow boundary changes. Our proposed variant estimates stroke width to choose the window, masks and interpolates text before estimating the background, and applies channel-specific correction with a gain limit. We also compare pretrained DocRes deshadowing. We tune the camera pilot and phone extension separately, and freeze their parameters before testing. These modifications are hypotheses to test. We do not assume that stronger background correction will always preserve the handwriting or improve recognition.

### Slide 5: Dataset

**Charles Zhang - 3:55 to 5:00**

We have collected seven unique handwritten pages. The original three pages support both the deblur pilot and the camera-shadow pilot, so we do not count them twice. Deblur includes twenty-one real photos and eighteen synthetic variants. The camera-shadow study includes twelve real photos and twenty-one synthetic variants. Four new pages extend the shadow study to phones, with fourteen main photos and twenty-eight synthetic variants. All variants of one page stay in the same tuning or test split. We use our data for parameter development and evaluation, without training the neural models. For existing datasets, we plan HCCD and IAM, but have no benchmark results yet. Further collection will add independent pages, writers, confirmed devices, pencil writing, and mixed artifacts.

### Slide 6: Preliminary results: Blur

**Qianli Ma - 5:00 to 6:15**

These results use six real blurred photographs of one held-out page. The original character error rate is forty point zero seven percent. Fixed RL lowers it to thirty-seven point one one, and Wiener reaches thirty-five point nine two. Our tiled adaptive RL reaches thirty-two point one eight, improving on fixed RL by four point nine three percentage points. DocRes reaches twenty-one point seven two, the lowest error among the main methods. Word error rates show the same broad ordering in the table. However, the proposed components do not all help. Removing total-variation regularization gives a lower test CER than the full adaptive version, and early stopping gives the same score in this pilot. We retain the candidate chosen on tuning data, rather than selecting a new winner after testing. With only one independent test page, these results cannot establish broad generalization.

### Slide 7: Preliminary results: Shadow

**Wuxi Chen - 6:15 to 7:30**

The main chart shows six shadow photographs from two held-out phone pages. Original CER is two point seven one percent. Fixed-window normalization lowers it to two point zero five. The full stroke-aware version reaches two point two four, and DocRes reaches two point three one. All improve the aggregate score, but our full adaptation does not beat the fixed baseline. The condition table explains the uneven benefit. For deep hard shadows, fixed normalization reduces CER from three point five two to zero point eight eight percent. For ordinary hard shadows, it increases CER from two point two zero to two point eight six. The earlier camera pilot also improves substantially after normalization, but its full adaptation still does not beat fixed window. We report the groups separately. These findings motivate better window transfer and a future policy that skips unnecessary preprocessing.

### Slide 8: Next steps

**Charles Zhang - 7:30 to 8:00**

Next, we will evaluate existing datasets and collect more independent pages. We will revisit blur regularization and shadow-window transfer, then add geometry and test module combinations. All three members will rehearse together for eight minutes. We will confirm our presentation order, attend the full session, and upload by midnight on November twentieth. Thank you.

## Presentation-day checklist

- All members attend the entire presentation session.
- Confirm the team presentation order and be ready when called.
- Rehearse together and finish within 15 seconds of eight minutes.
- Submit the presentation by midnight on November 20, 2026.
- Confirm the upload destination and any platform-specific deadline display before submitting.

## Accuracy reminders

- HCCD and IAM evaluation is planned, not completed. Pretrained model weights do not count as dataset evaluation.
- The two original pilots reuse p03. Captures and synthetic variants do not create independent pages.
- The camera and phone shadow experiments use separate tuning and should not be pooled into one score.
- The combined restoration pipeline, geometry and routing remain future work.
- These slides and notes use saved experiments, without new restoration, OCR or training runs.
