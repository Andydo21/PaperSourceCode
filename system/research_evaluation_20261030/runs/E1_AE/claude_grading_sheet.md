# Blind grading sheet (labels: correct / partial / wrong / no_answer, per GRADING_RUBRIC.md)

## P001
QUESTION: Digital Twin Software kết hợp hai nền tảng nào và hỗ trợ những công việc gì trước khi mua thiết bị thật?
REFERENCE: Kết hợp realvirtual.io với Unity; hỗ trợ kiểm tra bố trí thiết bị trước khi mua, đào tạo người vận hành và giảm thời gian thiết lập/điều chỉnh.
GOLD FACTS: [{"subject": "Digital Twin Software", "attribute": "platforms_and_uses", "value": ["realvirtual.io", "Unity", "kiểm tra bố trí trước khi mua", "đào tạo", "giảm thời gian thiết lập"], "condition": null, "evidence_ids": ["a3:v1000000:r1000023:block:1001491:1:0"]}]

- **X129**: Digital Twin Software kết hợp hai nền tảng là realvirtual.io và Unity.

## P002
QUESTION: realvirtual.io Professional hỗ trợ những giao diện và kết nối nào để mô phỏng thiết bị?
REFERENCE: Hỗ trợ TwinCAT và OPC UA, kết nối PLC và software wiring; thư viện asset có băng tải và động cơ.
GOLD FACTS: [{"subject": "Digital Twin Software", "attribute": "simulation_interfaces", "value": ["TwinCAT", "OPC UA", "PLC connections", "software wiring"], "condition": null, "evidence_ids": ["a3:v1000000:r1000023:block:1001506:1:0"]}]

- **X059**: Realvirtual.io Professional hỗ trợ TwinCAT và OPC UA interfaces, PLC connections, và software wiring.
- **X076**: realvirtual.io Professional hỗ trợ TwinCAT và OPC UA interfaces, PLC connections, và software wiring.

## P003
QUESTION: realvirtual.io Professional là phần bổ sung cho nền tảng nào, và thư viện của nó có những ví dụ thiết bị gì?
REFERENCE: Là add-on cho Unity; các ví dụ asset được nêu là băng tải và động cơ.
GOLD FACTS: [{"subject": "Digital Twin Software", "attribute": "platform_and_assets", "value": ["Unity", "conveyors", "motors"], "condition": null, "evidence_ids": ["a3:v1000000:r1000023:block:1001506:1:0"]}]

- **X011**: Realvirtual.io Professional là phần bổ sung cho nền tảng Unity.
- **X055**: realvirtual.io Professional là phần bổ sung cho nền tảng Unity và thư viện của nó bao gồm các ví dụ thiết bị như conveyor và motor.
- **X073**: realvirtual.io Professional là phần bổ sung cho nền tảng Unity.

## P004
QUESTION: RC8 Controller Protective Box Light có cấp bảo vệ và khối lượng bao nhiêu? Khối lượng đó có gồm controller không?
REFERENCE: Cấp bảo vệ IP54 hoặc tương đương; khoảng 17,5 kg, không gồm robot controller.
GOLD FACTS: [{"subject": "RC8 Controller Protective Box Light", "attribute": "protection_and_weight", "value": {"protection": "IP54 or equivalent", "weight_kg": 17.5, "includes_controller": false}, "condition": null, "evidence_ids": ["a3:v1000001:r1000024:block:1001558:1:0"]}]

- **X042**: RC8 Controller Protective Box Light có cấp bảo vệ IP54 hoặc tương đương và khối lượng khoảng 17.5 kg (không bao gồm robot controller).
- **X115**: RC8 Controller Protective Box Light có cấp bảo vệ IP54 và khối lượng khoảng 17.5 kg (không bao gồm robot controller).

## P005
QUESTION: Những trường hợp nào phải dùng RC8 Controller Protective Box nguyên bản thay cho bản Light?
REFERENCE: VM Series; VS068/087 có trục bổ sung; MC8 có tổng công suất động cơ từ 2.000 W trở lên.
GOLD FACTS: [{"subject": "RC8 Controller Protective Box Light", "attribute": "light_variant_exclusions", "value": ["VM Series", "VS068/087 with additional axis", "MC8 total motor capacity >= 2000 W"], "condition": null, "evidence_ids": ["a3:v1000001:r1000024:block:1001547:1:0", "a3:v1000001:r1000024:block:1001562:1:0", "a3:v1000001:r1000024:block:1001563:1:0"]}]

- **X001**: RC8 Controller Protective Box nguyên bản phải được sử dụng thay cho bản Light trong các trường hợp sau: VM Series, VS068/087 với thêm trục, và MC8 (với tổng công suất động cơ là 2,000 W hoặc lớn hơn).
- **X054**: RC8 Controller Protective Box nguyên bản phải được sử dụng thay cho bản Light trong các trường hợp sau: VM Series, VS068/087 với thêm trục và MC8 (với tổng công suất động cơ là 2,000 W hoặc lớn hơn).
- **X116**: RC8 Controller Protective Box Light

## P006
QUESTION: Giới hạn nhiệt độ và độ ẩm của Protective Box Light khi vận hành khác khi lưu kho/vận chuyển thế nào?
REFERENCE: Vận hành: 0–40 °C, không quá 90% RH, không ngưng tụ. Lưu kho/vận chuyển: −10–60 °C, không quá 75% RH, không ngưng tụ.
GOLD FACTS: [{"subject": "RC8 Controller Protective Box Light", "attribute": "environment_limits", "value": {"operation": "0–40 °C; <=90% RH; non-condensing", "storage_transport": "-10–60 °C; <=75% RH; non-condensing"}, "condition": null, "evidence_ids": ["a3:v1000001:r1000024:block:1001558:1:0"]}]

- **X012**: Khi vận hành, nhiệt độ và độ ẩm của Protective Box Light được giới hạn trong khoảng từ 0°C đến 40°C, với độ ẩm không vượt quá 90% RH (không kondens). Trong khi lưu kho hoặc vận chuyển, nhiệt độ và độ ẩm được giới hạn trong khoảng từ -10°C đến 60°C, với độ ẩm không vượt quá 75% RH (không kondens).
- **X040**: Khi vận hành, nhiệt độ tối đa cho Protective Box Light là 40°C và độ ẩm tối đa là 90% RH (không kondens). Khi lưu kho hoặc vận chuyển, nhiệt độ tối đa là 60°C và độ ẩm tối đa là 75% RH (không kondens).
- **X066**: Khi vận hành, nhiệt độ tối đa là 40°C và độ ẩm tối đa là 90% RH (không kondens). Khi lưu kho hoặc vận chuyển, nhiệt độ tối đa là 60°C và độ ẩm tối đa là 75% RH (không kondens).

## P007
QUESTION: Khi điều chỉnh khe hở bugi Iridium Power, dụng cụ không được chạm vào những bộ phận nào và phải kiểm tra lại bằng gì?
REFERENCE: Không được chạm điện cực trung tâm iridium hoặc phần sứ; kiểm tra lại bằng dụng cụ đo khe hở đã hiệu chuẩn.
GOLD FACTS: [{"subject": "Spark Plug Installation", "attribute": "gapping_precautions", "value": ["không chạm điện cực trung tâm iridium", "không chạm phần sứ", "dụng cụ đo đã hiệu chuẩn"], "condition": null, "evidence_ids": ["a3:v1000002:r1000035:block:1002153:1:0", "a3:v1000002:r1000035:block:1002154:1:0"]}]

- **X064**: Dụng cụ không được chạm vào Iridium Center Electrode hoặc Porcelain Center.
- **X082**: Dụng cụ không được chạm vào các bộ phận sau khi điều chỉnh khe hở bugi Iridium Power: Iridium Center Electrode hoặc Porcelain Center.
- **X092**: Dụng cụ không được chạm vào các bộ phận sau: khe hở bugi Iridium Center Electrode và Porcelain.
- **X135**: Dụng cụ không được chạm vào các bộ phận sau: Iridium Center Electrode và Porcelain.

## P008
QUESTION: Với bugi 14 mm flat seat mới, ren không bôi trơn, mô-men siết cho nắp máy gang và nhôm lần lượt là bao nhiêu?
REFERENCE: Nắp máy gang: 35–40 N·m; nắp máy nhôm: 20–30 N·m. Bảng áp dụng cho bugi mới với ren không bôi trơn.
GOLD FACTS: [{"subject": "Spark Plug Installation", "attribute": "14mm_flat_seat_torque", "value": {"cast_iron_Nm": [35, 40], "aluminum_Nm": [20, 30]}, "condition": "Bugi mới; ren không bôi trơn", "evidence_ids": ["a3:v1000002:r1000035:block:1002158:1:0", "a3:v1000002:r1000035:block:1002175:1:0"]}]

- **X108**: Mô-men siết cho nắp máy gang là 35-40 N·m, và mô-men siết cho nắp máy nhôm là 20-30 N·m.
- **X123**: Mô-men siết cho nắp máy gang và nhôm lần lượt là 35-40 N·m và 20-30 N·m.
- **X145**: Mô-men siết cho nắp máy gang là 35-40 N·m (26-30 lb·ft) và cho nắp máy nhôm là 20-30 N·m (15-22 lb·ft).

## P009
QUESTION: Nếu ren bugi được bôi trơn thì tài liệu yêu cầu điều chỉnh mô-men siết như thế nào và vì sao?
REFERENCE: Giảm mô-men siết khoảng một phần ba để tránh siết quá chặt.
GOLD FACTS: [{"subject": "Spark Plug Installation", "attribute": "lubricated_thread_torque_reduction", "value": "approximately 1/3", "condition": "Ren được bôi trơn", "evidence_ids": ["a3:v1000002:r1000035:block:1002175:1:0"]}]

- **X068**: Tài liệu yêu cầu điều chỉnh mô-men siết giảm khoảng 1/3 nếu ren bugi được bôi trơn.
- **X089**: Nếu ren bugi được bôi trơn, tài liệu yêu cầu điều chỉnh mô-men siết để đảm bảo rằng ren không bị trượt hoặc bị hỏng. Điều này đòi hỏi việc kiểm tra và điều chỉnh mô-men siết của ren bugi để đảm bảo rằng nó có thể chịu được tải trọng mà không bị trượt hoặc bị hỏng.
- **X110**: Tài liệu yêu cầu điều chỉnh mô-men siết khi ren bugi được bôi trơn là để đảm bảo rằng ren bugi có thể chịu được tải trọng mà nó phải chịu trong quá trình sử dụng. Điều này giúp tránh sự cố như rò rỉ hoặc hỏng hóc do tải trọng không cân đối.

## P010
QUESTION: Trong sơ đồ và chú giải Iridium Racing, nhãn A và G chỉ hai điện cực có vật liệu và đường kính nào?
REFERENCE: A: điện cực mass bằng 100% platinum, 0,8 mm. G: điện cực trung tâm iridium siêu mảnh, đường kính 0,4 mm.
GOLD FACTS: [{"subject": "Iridium Racing spark plug", "attribute": "electrodes_A_G", "value": {"A": "100% platinum ground electrode, 0.8 mm", "G": "iridium center electrode, 0.4 mm"}, "condition": null, "evidence_ids": ["a3:v1000003:r1000036:block:1002271:1:0", "a3:v1000003:r1000036:block:1002290:1:0"]}]

- **X025**: A. 100% PLATINUM 0.8 MM GROUND ELECTRODE G. ULTRA-FINE 0.4-MM DIAMETER IRIDIUM CENTER ELECTRODE
- **X032**: nhãn A và G chỉ hai điện cực có vật liệu và đường kính là 0.8 mm và 0.4 mm
- **X087**: A. 100% PLATINUM 0.8 MM GROUND ELECTRODE

## P011
QUESTION: Lớp silicone oil trên phần cách điện của bugi Iridium Racing được dùng để ngăn vấn đề gì trước cuộc đua?
REFERENCE: Đặc tính đẩy nước giúp hạn chế ẩm và carbon trên bề mặt cách điện, tránh giảm khả năng cách điện và các vấn đề khởi động do muội carbon/bridging.
GOLD FACTS: [{"subject": "Iridium Racing spark plug", "attribute": "silicone_oil_function", "value": "Giữ bề mặt cách điện tránh ẩm và carbon; bảo vệ khả năng cách điện", "condition": null, "evidence_ids": ["a3:v1000003:r1000036:block:1002281:1:0"]}]

- **X030**: lớp silicone oil được sử dụng để ngăn ngừa vấn đề bắt đầu cuộc đua do các vấn đề liên quan đến chất bám carbon và các đầu tiếp điểm bị nối lại.
- **X083**: Lớp silicone oil trên phần cách điện của bugi Iridium Racing được dùng để ngăn vấn đề bắt đầu cuộc đua gặp trục trặc do các vấn đề liên quan đến chất bám carbon và các đầu tiếp điểm bị nối lại.
- **X143**: Lớp silicone oil trên phần cách điện của bugi Iridium Racing được dùng để ngăn vấn đề bắt đầu xe bị hỏng do lắng cặn và các đầu tiếp xúc bị nối lại trước khi cuộc đua bắt đầu.

## P012
QUESTION: Trong quy tắc mã bugi Iridium Racing, ký hiệu I biểu thị gì và U, XU tương ứng cỡ ren nào?
REFERENCE: I là Iridium; U là ren 10 mm; XU là ren 12 mm.
GOLD FACTS: [{"subject": "Iridium Racing plug models", "attribute": "plug_code_mapping", "value": {"I": "Iridium", "U": "10 mm", "XU": "12 mm"}, "condition": null, "evidence_ids": ["a3:v1000004:r1000037:block:1002404:1:0"]}]

- **X026**: I biểu thị Iridium, U tương ứng cỡ ren 10mm, XU tương ứng cỡ ren 12mm.
- **X037**: I biểu thị Iridium và U, XU tương ứng cỡ ren 10mm và 12mm.

## P013
QUESTION: So sánh IU01* và IXU01*: đường kính ren và chiều cao bugi của mỗi loại là bao nhiêu?
REFERENCE: IU01*: đường kính ren 10 mm, chiều cao 50 mm. IXU01*: đường kính ren 12 mm, chiều cao 51 mm.
GOLD FACTS: [{"subject": "Iridium Racing plug models", "attribute": "IU01_IXU01_dimensions", "value": {"IU01": {"thread_mm": 10, "height_mm": 50}, "IXU01": {"thread_mm": 12, "height_mm": 51}}, "condition": null, "evidence_ids": ["a3:v1000004:r1000037:block:1002409:1:0"]}]

- **X098**: Đường kính ren của IU01* là 10 mm, IXU01* là 12 mm. Chiều cao bugi của IU01* là 50 mm, IXU01* là 51 mm.
- **X139**: Đường kính ren của IU01* là 10 mm và IXU01* là 12 mm. Chiều cao bugi của IU01* là 50 mm và IXU01* là 51 mm.

## P014
QUESTION: Trong bảng chẩn đoán máy nén, khi áp suất phía cao bất thường và ngay sau khi dừng máy nén giảm nhanh về khoảng 28 psi, nguyên nhân và xử lý được nêu là gì?
REFERENCE: Có không khí lọt vào chu trình lạnh; xả môi chất, hút chân không đầy đủ rồi nạp lại.
GOLD FACTS: [{"subject": "A/C compressor", "attribute": "high_pressure_drop_28psi", "value": {"cause": "Air entered in refrigerating cycle", "remedy": "Discharge refrigerant, evacuate sufficiently, recharge"}, "condition": null, "evidence_ids": ["a3:v1000005:r1000038:block:1002512:1:0"]}]

- **X044**: Nguyên nhân và xử lý cho áp suất phía cao bất thường và giảm nhanh về 28 psi ngay sau khi dừng máy nén là do sự xâm nhập không khí vào chu trình làm lạnh. Xử lý cần thực hiện là: Discharge refrigerant and after sufficient evacuating, recharge refrigerant.
- **X045**: Nguyên nhân và xử lý cho áp suất phía cao bất thường và giảm nhanh về khoảng 28 psi ngay sau khi dừng máy nén là do có khí vào trong chu trình làm lạnh. Xử lý cần phải xả gas làm lạnh và sau khi xả đủ, mới bơm lại gas.
- **X067**: Nguyên nhân và xử lý cho áp suất phía cao bất thường và ngay sau khi dừng máy nén giảm nhanh về khoảng 28 psi là do có khí vào trong chu trình làm lạnh. Xử lý cần phải xả gas làm lạnh và sau khi xả đủ, mới bơm lại gas.
- **X109**: Nguyên nhân và xử lý cho tình trạng áp suất phía cao bất thường và giảm nhanh về khoảng 28 psi ngay sau khi dừng máy nén là do có khí vào trong chu trình làm lạnh. Xử lý cần thực hiện như sau: Discharge refrigerant and after sufficient evacuating, recharge refrigerant.

## P015
QUESTION: Khi thấy các bu-lông của máy nén bị dính dầu, bảng chẩn đoán nêu vị trí rò gas và biện pháp gì?
REFERENCE: Gas rò từ các phần bắt bu-lông; siết lại bu-lông.
GOLD FACTS: [{"subject": "A/C compressor", "attribute": "oil_stained_bolts", "value": {"cause": "Gas leaking from bolted parts", "remedy": "Retighten bolts"}, "condition": null, "evidence_ids": ["a3:v1000005:r1000038:block:1002516:1:0"]}]

- **X005**: Khi thấy các bu-lông của máy nén bị dính dầu, bảng chẩn đoán nêu rằng vị trí rò gas là bu-lông bị dính dầu và biện pháp là retighten bolts.
- **X008**: Khi thấy các bu-lông của máy nén bị dính dầu, bảng chẩn đoán nêu vị trí rò gas là từ bu-lông và biện pháp là retighten bolts.
- **X086**: Khi thấy các bu-lông của máy nén bị dính dầu, bảng chẩn đoán nêu vị trí rò gas là 'Gas leaking from bolted parts.' và biện pháp là 'Retighten bolts.'
- **X114**: Khi thấy các bu-lông của máy nén bị dính dầu, bảng chẩn đoán nêu vị trí rò gas là từ

## P016
QUESTION: Khi ly hợp không hút nhưng hệ thống dây điện bình thường, nguyên nhân và biện pháp trong bảng Clutch là gì?
REFERENCE: Cuộn coil bị đứt mạch (coil open); thay thế.
GOLD FACTS: [{"subject": "Clutch / Expansion Valve", "attribute": "no_attraction_normal_wiring", "value": {"cause": "Coil open", "remedy": "Replace"}, "condition": "Wiring normal", "evidence_ids": ["a3:v1000006:r1000032:block:1002023:1:0"]}]

- **X091**: Nguyên nhân có thể là coil open hoặc switch parts contact defective. Biện pháp là thay thế coil hoặc sửa chữa hoặc thay thế các bộ phận liên quan.
- **X113**: Nguyên nhân có thể là coil open. Biện pháp là thay thế.
- **X118**: Nguyên nhân có thể là coil open và biện pháp là thay thế.

## P017
QUESTION: Khi đầu ra van tiết lưu không lạnh và không cảm nhận được chênh lệch nhiệt đầu vào/đầu ra, bảng nêu hai nguyên nhân và cách xử lý tương ứng nào?
REFERENCE: Ống cảm nhiệt rò gas: thay van tiết lưu. Môi chất trong chu trình không đủ: sửa điểm rò gas rồi nạp môi chất.
GOLD FACTS: [{"subject": "Clutch / Expansion Valve", "attribute": "expansion_valve_outlet_not_cold", "value": {"heat_sensing_tube_leak": "replace expansion valve", "insufficient_refrigerant": "repair leak and charge refrigerant"}, "condition": null, "evidence_ids": ["a3:v1000006:r1000032:block:1002024:1:0"]}]

- **X009**: Nguyên nhân và cách xử lý tương ứng là: Heat sensitizing tube gas leakage và Repair gas leakage point and charge refrigerant.
- **X077**: Nguyên nhân và cách xử lý tương ứng là: Heat sensitizing tube gas leakage và Amount of refrigerant in cycle insufficient.

## P018
QUESTION: Trong ca A/C hai dàn làm mát kém, máy nén và van tiết lưu phía trước đã được kiểm tra hoặc xử lý thế nào trước khi xác định nguyên nhân phía sau?
REFERENCE: Máy nén đã được xác nhận hoạt động tốt; van tiết lưu phía trước vừa được thay gần đây.
GOLD FACTS: [{"subject": "Rear expansion valve in dual A/C system", "attribute": "prior_diagnostic_state", "value": {"compressor": "confirmed OK", "front_expansion_valve": "recently replaced"}, "condition": null, "evidence_ids": ["a3:v1000007:r1000039:block:1002594:1:0"]}]

- **X031**: The front expansion valve was replaced recently.
- **X050**: Van tiết lưu phía trước đã được thay thế gần đây.
- **X075**: Máy nén và van tiết lưu phía trước đã được kiểm tra và thay thế nếu cần thiết.
- **X088**: Máy nén và van tiết lưu phía trước đã được kiểm tra và van tiết lưu phía trước đã được thay thế gần đây.

## P019
QUESTION: Ống cảm nhiệt của van tiết lưu phía sau bị lỏng gây làm mát kém qua cơ chế nào?
REFERENCE: Không đọc đúng nhiệt độ đầu ra giàn bay hơi, khiến van mở quá mức và nhiều môi chất hơn chảy về dàn lạnh phía sau.
GOLD FACTS: [{"subject": "Rear expansion valve in dual A/C system", "attribute": "loose_rear_sensing_tube_effect", "value": "Đọc sai nhiệt độ đầu ra giàn bay hơi → van mở quá mức → tăng dòng môi chất về dàn sau", "condition": null, "evidence_ids": ["a3:v1000007:r1000039:block:1002595:1:0"]}]

- **X003**: Đây là do sự không chính xác trong việc đọc nhiệt độ tại đầu ra của tản nhiệt, dẫn đến van tiết lưu mở rộng quá mức cần thiết và cho phép lưu lượng nhiều hơn của chất lạnh chảy vào đơn vị làm mát phía sau.
- **X029**: Cơ chế làm mát kém qua việc mở van tiết lưu quá mức do ống cảm nhiệt của van tiết lưu phía sau bị lỏng.
- **X106**: The poor cooling performance is due to the thermosensitive tube of the rear expansion valve becoming loose and not reading the evaporator outlet temperature accurately.
- **X130**: Cơ chế làm mát kém qua việc mở rộng van tiết lưu quá mức.

## P020
QUESTION: Tài liệu hướng dẫn cố định lại ống cảm nhiệt phía sau ở đâu và cần tham khảo gì về cách nhiệt?
REFERENCE: Cố định chặt vào rãnh phù hợp trên ống áp suất thấp của dàn sau; tham khảo thông tin dịch vụ của nhà sản xuất để đáp ứng yêu cầu cách nhiệt.
GOLD FACTS: [{"subject": "Rear expansion valve in dual A/C system", "attribute": "rear_sensing_tube_correction", "value": "Secure to appropriate groove on rear cooling unit low-pressure tube; consult manufacturer insulation requirements", "condition": null, "evidence_ids": ["a3:v1000007:r1000039:block:1002597:1:0"]}]

- **X033**: Cố định lại ống cảm nhiệt phía sau ở vị trí phù hợp trên lỗ thấp của ống làm lạnh phía sau. Cần tham khảo thông tin dịch vụ từ nhà sản xuất để đáp ứng các yêu cầu cách nhiệt đúng.
- **X065**: Cố định lại ống cảm nhiệt phía sau ở vị trí phù hợp trên ống thấp áp của đơn vị làm lạnh phía sau.
- **X134**: Cố định lại ống cảm nhiệt phía sau nên được thực hiện tại vị trí phù hợp trên ống thấp áp của đơn vị làm lạnh phía sau. Cần tham khảo thông tin dịch vụ từ nhà sản xuất để đáp ứng các yêu cầu về cách nhiệt.

## P021
QUESTION: Sau khi lắp máy nén và tháo/lắp ly hợp từ, tiếng ồn kèm làm mát kém có thể liên quan đến chi tiết lắp sai nào?
REFERENCE: Có thể vòng hãm giữ stator và rotor được lắp không đúng.
GOLD FACTS: [{"subject": "Compressor snap ring", "attribute": "post_installation_noise_possible_cause", "value": "Improperly installed snap ring securing stator and rotor", "condition": "Sau lắp máy nén, có magnetic clutch R&R", "evidence_ids": ["a3:v1000008:r1000075:block:1003068:1:0", "a3:v1000008:r1000075:block:1003069:1:0"]}]

- **X028**: Tiếng ồn kèm làm mát kém có thể liên quan đến việc lắp sai snap ring dùng để giữ stator và rotor.
- **X058**: Chi tiết lắp sai có thể liên quan đến việc lắp sai snap ring của máy nén.
- **X072**: Tiếng ồn kèm làm mát kém có thể liên quan đến việc lắp sai snap ring của máy nén.

## P022
QUESTION: Vòng hãm có mép vát phải quay về phía nào khi lắp vào máy nén, và phải bảo đảm điều gì?
REFERENCE: Mép vát quay ra xa máy nén; vòng phải ngồi hoàn toàn vào vị trí và giữ chắc stator, rotor.
GOLD FACTS: [{"subject": "Compressor snap ring", "attribute": "snap_ring_orientation", "value": "Beveled edge facing away from compressor; fully seated and securely retaining stator/rotor", "condition": null, "evidence_ids": ["a3:v1000008:r1000075:block:1003070:1:0"]}]

- **X004**: Vòng hãm có mép vát phải quay về phía xa máy nén.
- **X061**: Vòng hãm có mép vát phải quay về phía sau khi lắp vào máy nén.
- **X062**: Vòng hãm có mép vát phải quay về phía xa máy nén khi lắp vào máy nén.
- **X070**: Vòng hãm có mép vát phải quay về phía ngoài khi lắp vào máy nén.

## P023
QUESTION: Khi ly hợp máy nén không đóng và đèn A/C nhấp nháy trong ca được nêu, bộ phận nào bị ngắt và gây ra hai triệu chứng đó?
REFERENCE: Rơ-le ly hợp từ bị ngắt, làm ly hợp nhả và đèn A/C nhấp nháy.
GOLD FACTS: [{"subject": "Magnetic clutch relay", "attribute": "clutch_flashing_cause", "value": "Magnetic clutch relay disengaging", "condition": null, "evidence_ids": ["a3:v1000009:r1000040:block:1002688:1:0", "a3:v1000009:r1000040:block:1002689:1:0"]}]

- **X018**: Magnetic clutch relay
- **X093**: Bộ phận bị ngắt là relay magnetics clutch.
- **X127**: Magnetic Clutch Relay

## P024
QUESTION: Nếu có đúng các triệu chứng của tài liệu và rơ-le mang Toyota P/N 90987-02022, phải thay bằng mã nào?
REFERENCE: Thay rơ-le Toyota P/N 90987-02022 bằng rơ-le mới Toyota P/N 90987-02028.
GOLD FACTS: [{"subject": "Magnetic clutch relay", "attribute": "relay_part_replacement", "value": {"old": "90987-02022", "new": "90987-02028"}, "condition": "Có các triệu chứng đã mô tả và mã rơ-le cũ khớp", "evidence_ids": ["a3:v1000009:r1000040:block:1002697:1:0"]}]

- **X038**: Mã mới cần thay thế là 90987-02028.
- **X097**: Thay bằng mã 90987-02028.
- **X144**: Thay bằng mã 90987-02028

## P025
QUESTION: Chú thích mở rộng phạm vi cho Toyota Matrix và Toyota Sienna nêu những đời xe nào, và việc mở rộng đó có điều kiện gì?
REFERENCE: Cả Matrix và Sienna đều được nêu đời 2003–2004; tài liệu nói có thể gặp trên các model có cấu hình hệ thống tương tự, không khẳng định mọi xe đều có lỗi.
GOLD FACTS: [{"subject": "Magnetic clutch relay", "attribute": "relay_case_extended_applicability", "value": {"Matrix": "2003–2004", "Sienna": "2003–2004"}, "condition": "May also be seen in models with similar system configurations", "evidence_ids": ["a3:v1000009:r1000040:block:1002698:1:0"]}]

- **X007**: Toyota Matrix và Toyota Sienna đều có thể được mở rộng phạm vi trong các đời xe từ 2003 đến 2004.
- **X024**: Toyota Matrix và Toyota Sienna đều thuộc đời 2003-2004.

## P026
QUESTION: Tài liệu Water Temperature Switch hướng dẫn kiểm tra thông mạch ở nhiệt độ phòng giữa hai điểm nào? Kết quả hở mạch có ý nghĩa gì?
REFERENCE: Đo giữa vỏ và chân cực của công tắc nhiệt độ nước; nếu hở mạch thì công tắc đã hỏng và phải thay.
GOLD FACTS: [{"subject": "A/C water temperature switch", "attribute": "water_temperature_switch_test", "value": "Continuity between housing and switch terminal; open circuit means failed and replace", "condition": "Ở nhiệt độ phòng", "evidence_ids": ["a3:v1000010:r1000076:block:1003166:1:0"]}]

- **X051**: Kiểm tra thông mạch ở nhiệt độ phòng giữa hai điểm là giữa thân và đầu của van nhiệt độ nước.
- **X060**: Kết quả hở mạch có ý nghĩa là thiết bị nước đã hỏng và cần được thay thế.
- **X096**: Tài liệu Water Temperature Switch hướng dẫn kiểm tra thông mạch ở nhiệt độ phòng giữa hai điểm là giữa thân và đầu của van nhiệt độ nước.

## P027
QUESTION: Khi lắp công tắc nhiệt độ nước A/C, tài liệu cho phép dùng dụng cụ gì và cấm những thao tác/vật liệu nào?
REFERENCE: Dùng dụng cụ cầm tay với đầu khẩu sâu; không siết quá lực, không dùng dụng cụ khí nén, không làm rơi/va đập công tắc và không dùng băng làm kín.
GOLD FACTS: [{"subject": "A/C water temperature switch", "attribute": "water_temperature_switch_installation", "value": "Hand tools with deep socket; no over-torque, air tools, dropping/striking or sealing tape", "condition": null, "evidence_ids": ["a3:v1000010:r1000076:block:1003173:1:0"]}]

- **X015**: Khi lắp công tắc nhiệt độ nước A/C, tài liệu cho phép dùng dụng cụ chỉ có tay và cấm sử dụng các vật liệu như keo密封胶.
- **X023**: Khi lắp công tắc nhiệt độ nước A/C, tài liệu cho phép dùng dụng cụ chỉ có tay và khuyên không sử dụng dụng cụ khí và vật liệu bảo vệ kín.
- **X094**: Khi lắp công tắc nhiệt độ nước A/C, tài liệu cho phép dùng dụng cụ chỉ có các công cụ tay với ốc đúc sâu. Không được sử dụng khí nén vì động tác ratchet cao tốc có thể gây hư hại cho công tắc. Tránh rơi hoặc đánh công tắc trong quá trình lắp đặt.
- **X100**: Tài liệu cho phép dùng dụng cụ là chỉ sử dụng các công cụ tay với ốc đúc sâu. Không được sử dụng khí nén vì chuyển động nhanh của ratchet có thể gây hư hại cho công tắc. Tránh rơi hoặc đánh công tắc trong quá trình lắp đặt.

## P028
QUESTION: Bộ Camera Built-in Set của COBOTTA liệt kê những thành phần nào?
REFERENCE: AF Camera (N10-W02), End-effector EtherNet Cable và Camera Stay.
GOLD FACTS: [{"subject": "COBOTTA options", "attribute": "camera_set_components", "value": ["AF Camera (N10-W02)", "End-effector EtherNet Cable", "Camera Stay"], "condition": null, "evidence_ids": ["a3:v1000011:r1000025:block:1001588:1:0"]}]

- **X081**: Bộ Camera Built-in Set của COBOTTA liệt kê các thành phần sau: AF Camera (N10-W02), End-effector EtherNet Cable và Camera Stay.
- **X101**: AF Camera (N10-W02), End-effector EtherNet Cable, Camera Stay
- **X112**: Bộ Camera Built-in Set của COBOTTA liệt kê những thành phần sau: AF Camera (N10-W02), End-effector EtherNet Cable và Camera Stay.

## P029
QUESTION: Tùy chọn hút chân không của COBOTTA có cần máy nén khí bên ngoài không?
REFERENCE: Không; tài liệu nói công cụ này cho phép hút lấy vật mà không cần cung cấp máy nén khí ngoài.
GOLD FACTS: [{"subject": "COBOTTA options", "attribute": "vacuum_tool_external_air_compressor", "value": false, "condition": null, "evidence_ids": ["a3:v1000011:r1000025:block:1001605:1:0", "a3:v1000011:r1000025:block:1001606:1:0"]}]

- **X006**: COBOTTA không cần máy nén khí bên ngoài.
- **X016**: Tùy chọn hút chân không của COBOTTA không cần máy nén khí bên ngoài.
- **X049**: COBOTTA không cần máy nén khí bên ngoài để hút chân không.

## P030
QUESTION: EVP2 Guidance và EVP2 Runtime có vai trò và yêu cầu thiết bị khác nhau thế nào?
REFERENCE: Guidance chạy trên PC để thiết lập xử lý ảnh. Khi Runtime chạy, chỉ cần robot controller và camera kết nối để vận hành.
GOLD FACTS: [{"subject": "EVP2", "attribute": "guidance_runtime_roles", "value": {"Guidance": "PC setup", "Runtime": "controller and connected camera for operation"}, "condition": null, "evidence_ids": ["a3:v1000012:r1000026:block:1001645:1:0", "a3:v1000012:r1000026:block:1001646:1:0", "a3:v1000012:r1000026:block:1001647:1:0"]}]

- **X010**: EVP2 Guidance và EVP2 Runtime có vai trò và yêu cầu thiết bị khác nhau như sau: EVP2 Guidance là phần mềm được cài đặt trên máy tính để thực hiện các tác vụ xử lý hình ảnh, trong khi EVP2 Runtime chỉ cần robot controller và camera liên kết để hoạt động.
- **X041**: EVP2 Guidance và EVP2 Runtime có vai trò và yêu cầu thiết bị khác nhau như sau: - EVP2 Guidance là phần mềm chạy trên máy tính (PC), cho phép người dùng thiết lập các quá trình xử lý hình ảnh mà không cần lập trình. - EVP2 Runtime là phần mềm được tích hợp sẵn trong robot vision, chỉ yêu cầu robot controller và camera liên kết để hoạt động.
- **X069**: EVP2 Guidance và EVP2 Runtime có vai trò và yêu cầu thiết bị khác nhau như sau: - EVP2 Guidance chạy trên máy tính và xử lý các tác vụ liên quan đến xử lý hình ảnh. - EVP2 Runtime được tích hợp trong robot và chỉ cần robot controller và camera kết nối để hoạt động.
- **X124**: EVP2 Guidance và EVP2 Runtime có vai trò và yêu cầu thiết bị khác nhau như sau: EVP2 Guidance là phần mềm chạy trên máy tính (PC), được sử dụng để thiết lập các quá trình xử lý hình ảnh. Trong khi đó, EVP2 Runtime chỉ cần robot controller và camera kết nối để hoạt động.

## P031
QUESTION: EVP2 liệt kê năm chức năng tìm kiếm ảnh cơ bản nào?
REFERENCE: Shape search, Contrast search, Blob search, Color search và Auxiliary search.
GOLD FACTS: [{"subject": "EVP2", "attribute": "search_functions", "value": ["Shape search", "Contrast search", "Blob search", "Color search", "Auxiliary search"], "condition": null, "evidence_ids": ["a3:v1000012:r1000026:block:1001654:1:0"]}]

- **X021**: EVP2 liệt kê năm chức năng tìm kiếm ảnh cơ bản là: Shape search, Contrast search, Blob search, Color search, Auxiliary search.
- **X102**: EVP2 liệt kê năm chức năng tìm kiếm ảnh cơ bản là: Shape search, Contrast search, Blob search, Color search và Auxiliary search.
- **X105**: EVP2 liệt kê năm chức năng tìm kiếm ảnh cơ bản là: ■ Shape search, ■ Contrast search, ■ Blob search, ■ Color search, ■ Auxiliary search.

## P032
QUESTION: Để WINCAPS Plus tự sinh đường chạy tránh vật cản và có chu kỳ ngắn nhất, người dùng cần xác định những điểm nào?
REFERENCE: Xác định điểm bắt đầu và điểm kết thúc của chuyển động robot.
GOLD FACTS: [{"subject": "WINCAPS Plus", "attribute": "automatic_path_inputs", "value": ["start point", "end point"], "condition": null, "evidence_ids": ["a3:v1000013:r1000022:block:1001429:1:0"]}]

- **X000**: Để WINCAPS Plus tự sinh đường chạy tránh vật cản và có chu kỳ ngắn nhất, người dùng cần xác định những điểm start và end của robot.
- **X043**: Để WINCAPS Plus tự sinh đường chạy tránh vật cản và có chu kỳ ngắn nhất, người dùng cần xác định những điểm là điểm khởi đầu và điểm kết thúc của robot.

## P033
QUESTION: Home Position Guidance giả định gì về đường chạy tự động, và dùng RC8 cần thêm thiết bị gì theo chú thích?
REFERENCE: Giả định đường chạy tự động an toàn, không có vật cản; nếu dùng RC8 thì cần một IPC chuyên dụng riêng.
GOLD FACTS: [{"subject": "WINCAPS Plus", "attribute": "home_position_guidance_conditions", "value": {"path": "safe and obstacle-free", "RC8": "separate dedicated IPC"}, "condition": "Home Position Guidance; RC8 cho yêu cầu IPC", "evidence_ids": ["a3:v1000013:r1000022:block:1001431:1:0", "a3:v1000013:r1000022:block:1001432:1:0", "a3:v1000013:r1000022:block:1001433:1:0"]}]

- **X013**: Home Position Guidance giả định rằng đường chạy tự động an toàn, không có rào cản, và hệ thống tạo ra một đường đi cho robot để an toàn quay trở lại vị trí ban đầu từ đường đi tự động thu thập.
- **X095**: Home Position Guidance giả định rằng đường chạy tự động của robot an toàn, không có rào cản, và RC8 cần thêm một thiết bị IPC riêng biệt.
- **X122**: Home Position Guidance giả định rằng đường chạy tự động của robot an toàn, không có rào cản, và hệ thống tạo ra một đường đi cho phép robot trở về vị trí ban đầu từ đường chạy đã tự thu thập.
- **X136**: Home Position Guidance giả định rằng đường chạy tự động của robot là an toàn, không có vật cản, và hệ thống sẽ tạo ra một đường đi cho phép robot an toàn quay trở lại vị trí ban đầu từ đường đi tự động đã thu thập.

## P034
QUESTION: Dual-arm Control hỗ trợ những dòng robot nào và controller nào? Một controller điều khiển được bao nhiêu tay robot?
REFERENCE: HSR Series và HS-A1 Series, controller RC8A; một controller điều khiển hai tay robot.
GOLD FACTS: [{"subject": "Dual-arm Control", "attribute": "dual_arm_compatibility", "value": {"robots": ["HSR", "HS-A1"], "controller": "RC8A", "arms_per_controller": 2}, "condition": null, "evidence_ids": ["a3:v1000014:r1000084:block:1003639:1:0", "a3:v1000014:r1000084:block:1003642:1:0"]}]

- **X002**: Dual-arm Control hỗ trợ hai dòng robot là HSR và HS-A1.
- **X014**: Dual-arm Control hỗ trợ các dòng robot HSR Series và HS-A1 Series, và sử dụng controller RC8A. Một controller điều khiển được hai tay robot.
- **X017**: Dual-arm Control hỗ trợ các dòng robot HSR và HS-A1, và nó cũng tương thích với các loại controller có thể điều khiển hai tay robot.
- **X128**: Dual-arm Control hỗ trợ HSR Series và HS-A1 Series, và RC8A là controller tương thích.

## P035
QUESTION: Những chức năng nào giúp hai tay robot tránh va chạm trong không gian hẹp, và chức năng nào phục vụ vật dài hoặc nặng?
REFERENCE: Exclusive control và virtual fence giúp tránh va chạm; coordinated control dùng cho vật dài hoặc nặng.
GOLD FACTS: [{"subject": "Dual-arm Control", "attribute": "dual_arm_functions", "value": {"collision_avoidance": ["exclusive control", "virtual fence"], "long_heavy_objects": "coordinated control"}, "condition": null, "evidence_ids": ["a3:v1000014:r1000084:block:1003662:1:0"]}]

- **X133**: Chức năng giúp hai tay robot tránh va chạm trong không gian hẹp là Exclusive control và virtual fence functions. Chức năng phục vụ vật dài hoặc nặng là coordinated control function.
- **X141**: Chức năng giúp hai tay robot tránh va chạm trong không gian hẹp là Exclusive control và virtual fence functions. Chức năng phục vụ vật dài hoặc nặng là Coordinated control function.

## P036
QUESTION: LPH-040A1 có tổng chiều dài hai tay và tải trọng tối đa bao nhiêu?
REFERENCE: Tổng chiều dài 400 mm (200 + 200 mm); tải trọng tối đa 3 kg.
GOLD FACTS: [{"subject": "LPH-040A1", "attribute": "LPH_arm_length_and_payload", "value": {"arm_length_mm": 400, "payload_kg": 3}, "condition": null, "evidence_ids": ["a3:v1000015:r1000028:block:1001808:1:0"]}]

- **X117**: LPH-040A1 có tổng chiều dài hai tay là 400mm và tải trọng tối đa là 3kg.

## P037
QUESTION: Chu kỳ 0,45 giây của LPH được đo với tải, khoảng cách hai điểm và độ cao nào?
REFERENCE: Tải 2 kg, hai điểm cách nhau 300 mm, ở độ cao 25 mm.
GOLD FACTS: [{"subject": "LPH-040A1", "attribute": "LPH_cycle_test_conditions", "value": {"cycle_s": 0.45, "payload_kg": 2, "distance_mm": 300, "height_mm": 25}, "condition": null, "evidence_ids": ["a3:v1000015:r1000028:block:1001808:1:0", "a3:v1000015:r1000028:block:1001810:1:0"]}]

- **X035**: Chu kỳ 0,45 giây của LPH được đo với tải 3kg, khoảng cách hai điểm 300 mm và độ cao 25mm.
- **X084**: Chu kỳ 0,45 giây của LPH được đo với tải 2kg, khoảng cách hai điểm 300 mm và độ cao 25mm.
- **X120**: Câu chu kỳ 0,45 giây của LPH được đo với tải là 2kg, khoảng cách hai điểm là 300 mm và độ cao là 25mm.
- **X137**: Cycle time 0.45 giây của LPH được đo với tải 2kg, khoảng cách hai điểm 300 mm và độ cao 25mm.

## P038
QUESTION: Tính năng command-slave của LPH cho phép PLC điều khiển robot qua gì, hỗ trợ bao nhiêu loại lệnh và có cần lập trình phía robot không?
REFERENCE: Qua Function Block (FB), hỗ trợ 130 loại lệnh robot; không cần tạo chương trình phía robot. Tính năng command-slave được nêu là tùy chọn miễn phí.
GOLD FACTS: [{"subject": "LPH-040A1", "attribute": "LPH_PLC_command_slave", "value": {"interface": "Function Block", "command_types": 130, "robot_side_program_required": false, "option": "free"}, "condition": null, "evidence_ids": ["a3:v1000015:r1000028:block:1001793:1:0"]}]

- **X048**: command-slave của LPH cho phép PLC điều khiển robot qua Function Block (FB), hỗ trợ 130 loại lệnh và không cần lập trình phía robot.
- **X107**: Tính năng command-slave của LPH cho phép PLC điều khiển robot qua Function Block (FB), hỗ trợ 130 loại lệnh và không cần lập trình phía robot.
- **X121**: Tính năng command-slave của LPH cho phép PLC điều khiển robot qua Function Block (FB).

## P039
QUESTION: Áo bảo vệ robot cho chế biến thực phẩm tương thích robot/controller nào và loại cấu hình nào bị loại trừ?
REFERENCE: Robot VS068/VS087; controller RC8A và RC8. Không dùng cho Communication Interface Flange-A, UL specifications hoặc Cleanroom type.
GOLD FACTS: [{"subject": "Robot Protective Jacket for VS068/VS087", "attribute": "protective_jacket_compatibility", "value": {"robots": ["VS068", "VS087"], "controllers": ["RC8A", "RC8"], "excluded": ["Communication Interface Flange-A", "UL specifications", "Cleanroom type"]}, "condition": null, "evidence_ids": ["a3:v1000016:r1000029:block:1001835:1:0", "a3:v1000016:r1000029:block:1001836:1:0"]}]

- **X085**: Áo bảo vệ robot cho chế biến thực phẩm tương thích với robot VS068/VS087 và các controller RC8A, RC8. Loại cấu hình bị loại trừ là Communication Interface Flange-A, UL specifications, và Cleanroom type.
- **X125**: Áo bảo vệ robot cho chế biến thực phẩm tương thích với robot VS068 và VS087. Loại cấu hình bị loại trừ là VS050S2.
- **X142**: Áo bảo vệ robot cho chế biến thực phẩm tương thích với robot VS068 và VS087, và các loại controller RC8A và RC8.

## P040
QUESTION: Khi lắp áo bảo vệ, tải trọng tối đa của VS068 và VS087 thay đổi thế nào so với cấu hình tiêu chuẩn?
REFERENCE: Cả VS068 và VS087 đều giảm từ 7 kg ở cấu hình tiêu chuẩn xuống 6 kg khi lắp áo.
GOLD FACTS: [{"subject": "Robot Protective Jacket for VS068/VS087", "attribute": "jacket_payload_change", "value": {"VS068": {"standard_kg": 7, "jacket_kg": 6}, "VS087": {"standard_kg": 7, "jacket_kg": 6}}, "condition": null, "evidence_ids": ["a3:v1000016:r1000029:block:1001851:1:0"]}]

- **X027**: Tải trọng tối đa của VS068 và VS087 không thay đổi khi lắp áo bảo vệ so với cấu hình tiêu chuẩn.
- **X147**: Tải trọng tối đa của VS068 và VS087 không thay đổi khi lắp áo bảo vệ.

## P041
QUESTION: Phạm vi tuân thủ vật liệu tiếp xúc thực phẩm có ngoại lệ nào và có áp dụng cho tiêu chuẩn ngoài Nhật Bản không?
REFERENCE: Các vật liệu của phần có thể tiếp xúc thực phẩm tuân thủ tiêu chuẩn Nhật được nêu, ngoại trừ chỉ may; tài liệu nói không tuân thủ các tiêu chuẩn có hiệu lực ở các nước ngoài Nhật.
GOLD FACTS: [{"subject": "Robot Protective Jacket for VS068/VS087", "attribute": "food_contact_material_scope", "value": "Tuân thủ tiêu chuẩn Nhật được nêu, trừ chỉ may; không áp dụng tuân thủ tiêu chuẩn ngoài Nhật", "condition": null, "evidence_ids": ["a3:v1000016:r1000029:block:1001849:1:0"]}]

- **X052**: Vật liệu tiếp xúc thực phẩm trong sản phẩm này tuân thủ các quy định và tiêu chuẩn của Bộ Y tế và Bảo vệ Thực phẩm về An toàn Thực phẩm (Food Sanitation Act), ngoại trừ chỉ có sợi may không tuân thủ các tiêu chuẩn hiện hành ở các quốc gia ngoài Nhật Bản.
- **X063**: Có ngoại lệ trong phạm vi tuân thủ vật liệu tiếp xúc thực phẩm, cụ thể là chỉ có ngoại lệ đối với chỉ đan. Các vật liệu không tuân thủ các tiêu chuẩn hiện hành ở các nước ngoài Nhật Bản.
- **X074**: Vật liệu tiếp xúc thực phẩm tuân thủ theo các quy định của Bộ Y tế và An toàn Thực phẩm, ngoại trừ chỉ có sợi may. Vật liệu này không tuân thủ các tiêu chuẩn hiện hành ở các quốc gia ngoài Nhật Bản.
- **X080**: Vật liệu tiếp xúc thực phẩm tuân thủ theo các tiêu chuẩn của Bộ Y tế và Bảo vệ Thực phẩm, ngoại trừ chỉ có sợi may. Tuy nhiên, vật liệu không tuân thủ các tiêu chuẩn ở các quốc gia ngoài Nhật Bản.

## P042
QUESTION: VS-050S2 có tầm với, tải trọng tối đa và chu kỳ được công bố lần lượt bao nhiêu?
REFERENCE: Tầm với 520 mm, tải trọng tối đa 4 kg, chu kỳ 0,35 giây.
GOLD FACTS: [{"subject": "VS-050S2", "attribute": "VS050_reach_payload_cycle", "value": {"reach_mm": 520, "payload_kg": 4, "cycle_s": 0.35}, "condition": null, "evidence_ids": ["a3:v1000017:r1000081:block:1003443:1:0"]}]

- **X039**: VS-050S2 có tầm với là 520mm, tải trọng tối đa là 4kg và chu kỳ là 0.35 giây.
- **X079**: VS-050S2 có tầm với là 520mm, tải trọng tối đa là 4kg và chu kỳ là 0.35 sec.
- **X119**: VS-050S2 có tầm với 520mm, tải trọng tối đa 4kg và chu kỳ 0.35 sec.

## P043
QUESTION: VS-050S2 có cấp sạch và cấp bảo vệ nào ở cổ tay và thân máy?
REFERENCE: ISO Class 5; cổ tay IP67, thân máy (Unit) IP65.
GOLD FACTS: [{"subject": "VS-050S2", "attribute": "VS050_cleanliness_and_protection", "value": {"cleanliness": "ISO Class 5", "wrist": "IP67", "unit": "IP65"}, "condition": null, "evidence_ids": ["a3:v1000017:r1000081:block:1003450:1:0"]}]

- **X034**: VS-050S2 có cấp sạch ISO Class 5 và cấp bảo vệ Wrist IP67, Unit IP65.
- **X099**: VS-050S2 có cấp sạch và cấp bảo vệ như sau: Cấp sạch là ISO Class 5, cấp bảo vệ ở cổ tay là IP67 và thân máy là IP65.

## P044
QUESTION: Khi chọn electric gripper connection flange specification-A, giới hạn góc J5 của VS-050S2 thay đổi thành bao nhiêu so với tiêu chuẩn?
REFERENCE: Tiêu chuẩn J5 là ±115°; khi chọn tùy chọn này, J5 là +110° đến −102°.
GOLD FACTS: [{"subject": "VS-050S2", "attribute": "VS050_J5_option_range", "value": {"standard": "+115°/-115°", "flange_A": "+110°/-102°"}, "condition": "Khi chọn electric gripper connection flange specification-A", "evidence_ids": ["a3:v1000017:r1000081:block:1003483:1:0", "a3:v1000017:r1000081:block:1003487:1:0"]}]

- **X022**: +115°, -115°
- **X053**: +110, -102
- **X103**: Khi chọn electric gripper connection flange specification-A, giới hạn góc J5 của VS-050S2 thay đổi thành ±110, -102.
- **X126**: Khi chọn electric gripper connection flange specification-A, giới hạn góc J5 của VS-050S2 thay đổi thành ±115°.

## P045
QUESTION: Má phanh DENSO First Time Fit được mô tả thế nào về vật liệu gốm và hàm lượng đồng, và bộ kit có kèm phần cứng không?
REFERENCE: 100% ceramic, 100% copper-free; có kèm hardware kit.
GOLD FACTS: [{"subject": "DENSO First Time Fit brake pad kit", "attribute": "brake_pad_material_and_kit", "value": {"ceramic": "100%", "copper": "copper-free", "hardware_included": true}, "condition": null, "evidence_ids": ["a3:v1000018:r1000031:block:1001991:1:0"]}]

- **X078**: DENSO First Time Fit premium brake pads được mô tả là 100% ceramic và 100% copper-free. Bộ kit có kèm phần cứng.
- **X111**: DENSO First Time Fit premium brake pads are 100% ceramic and tested to perform within the same tolerances established in OE-level manufacturing processes. As a result, they are proven to perform better than competitors in categories of noise, vibration, durability, and low rotor wear. The N-rated, copper-free leaf designation indicates that these pads are copper-free.
- **X131**: Má phanh DENSO First Time Fit được mô tả là 100% Ceramic và 100% Copper-free. Bộ kit có kèm phần cứng.

## P046
QUESTION: Trong hình cấu tạo bộ má phanh, multilayer shim có chức năng gì và NVH là viết tắt của gì?
REFERENCE: Multilayer shim giúp giảm NVH; NVH là Noise, Vibration, and Harshness.
GOLD FACTS: [{"subject": "DENSO First Time Fit brake pad kit", "attribute": "brake_pad_shim_function", "value": "Mitigate NVH: Noise, Vibration, and Harshness", "condition": null, "evidence_ids": ["a3:v1000018:r1000031:block:1001959:1:0", "a3:v1000018:r1000031:block:1001978:1:0"]}]

- **X140**: Multilayer shim có chức năng mitigating NVH.

## P047
QUESTION: Trong bảng Conventional & Designer Wiper Blades, chiều dài 14 inch và 26 inch tương ứng bao nhiêu mm?
REFERENCE: 14 inch tương ứng 355 mm; 26 inch tương ứng 650 mm.
GOLD FACTS: [{"subject": "DENSO Wiper Blades", "attribute": "wiper_length_conversion", "value": {"inch_14_mm": 355, "inch_26_mm": 650}, "condition": null, "evidence_ids": ["a3:v1000019:r1000041:block:1002799:1:0"]}]

- **X056**: 14 inch tương ứng với 355 mm và 26 inch tương ứng với 650 mm
- **X104**: 14 inch tương ứng với 355 mm và 26 inch tương ứng với 650 mm.

## P048
QUESTION: Trong bảng Rear Wiper Blades, cỡ 12 inch/300 mm liệt kê những mã sản phẩm nào?
REFERENCE: 160-5512, 160-5612, 160-5712 và 160-5912.
GOLD FACTS: [{"subject": "DENSO Wiper Blades", "attribute": "rear_wiper_12inch_codes", "value": ["160-5512", "160-5612", "160-5712", "160-5912"], "condition": null, "evidence_ids": ["a3:v1000019:r1000041:block:1002805:1:0", "a3:v1000019:r1000041:block:1002806:1:0"]}]

- **X019**: Trong bảng Rear Wiper Blades, cỡ 12 inch/300 mm liệt kê những mã sản phẩm 160-5512 và 160-5612.
- **X036**: Cỡ 12 inch/300 mm liệt kê các mã sản phẩm 160-5512, 160-5612 và 160-5712.
- **X071**: 160-5512, 160-5612, 160-5712

## P049
QUESTION: So sánh LPH-040A1 và VS-050S2 về tầm với, tải trọng tối đa và chu kỳ. Hai giá trị chu kỳ có được đo ở cùng tải không?
REFERENCE: LPH: 400 mm, tải tối đa 3 kg, chu kỳ 0,45 s đo với tải 2 kg. VS-050S2: 520 mm, tải tối đa 4 kg, chu kỳ 0,35 s đo với tải 1 kg. Cả hai nêu khoảng cách 300 mm, độ cao 25 mm nhưng tải thử khác nhau, nên không coi đây là so sánh chu kỳ cùng tải.
GOLD FACTS: [{"subject": "LPH+VS050", "attribute": "cross_robot_specs_and_test_load", "value": {"LPH": {"reach_mm": 400, "max_payload_kg": 3, "cycle_s": 0.45, "test_load_kg": 2}, "VS050": {"reach_mm": 520, "max_payload_kg": 4, "cycle_s": 0.35, "test_load_kg": 1}}, "condition": "Hai điều kiện thử chu kỳ có tải khác nhau", "evidence_ids": ["a3:v1000015:r1000028:block:1001808:1:0", "a3:v1000015:r1000028:block:1001810:1:0", "a3:v1000017:r1000081:block:1003483:1:0", "a3:v1000017:r1000081:block:1003484:1:0"]}]

- **X046**: LPH-040A1 và VS-050S2 đều có chu kỳ là 0.45 giây và 0.35 giây tương ứng, nhưng không có thông tin về tải trọng tối đa và tầm với của cả hai robot. Do đó, không thể so sánh về tải trọng tối đa và tầm với. Chu kỳ của cả hai robot được đo ở cùng tải, vì cả hai đều có chu kỳ là 0.45 giây và 0.35 giây tương ứng.
- **X047**: LPH-040A1 và VS-050S2 đều có chu kỳ là 0.45sec và 0.35sec tương ứng.
- **X132**: LPH-040A1 và VS-050S2 đều có chu kỳ khác nhau. LPH-040A1 có chu kỳ là 0.45 sec, trong khi VS-050S2 có chu kỳ là 0.35 sec.
- **X138**: LPH-040A1 và VS-050S2 đều có tầm với 520mm và tải trọng tối đa là 4kg. Tuy nhiên, chu kỳ của LPH-040A1 là 0.35sec, trong khi VS-050S2 cũng có chu kỳ là 0.35sec. Do đó, hai giá trị chu kỳ có được đo ở cùng tải.

## P050
QUESTION: Trong tài liệu Protective Box Light và Dual-arm Control, RC8A đóng vai trò gì? Tên robot tương thích với Dual-arm Control là gì?
REFERENCE: RC8A là controller: được liệt kê là controller được hỗ trợ bởi Protective Box Light và controller tương thích với Dual-arm Control. Robot của Dual-arm Control là HSR Series và HS-A1 Series; không được gán RC8A thành tên robot.
GOLD FACTS: [{"subject": "BOX+DUALARM", "attribute": "controller_robot_role_separation", "value": {"RC8A": "controller", "dual_arm_robots": ["HSR Series", "HS-A1 Series"]}, "condition": null, "evidence_ids": ["a3:v1000001:r1000024:block:1001545:1:0", "a3:v1000001:r1000024:block:1001546:1:0", "a3:v1000014:r1000084:block:1003639:1:0"]}]

- **X020**: RC8A đóng vai trò là một loại robot tương thích với Dual-arm Control trong tài liệu Protective Box Light và Dual-arm Control.
- **X057**: RC8A đóng vai trò là một loại robot tương thích với Dual-arm Control.
- **X090**: RC8A đóng vai trò là một loại controller tương thích với Dual-arm Control.
- **X146**: RC8A đóng vai trò là một loại controller tương thích với Dual-arm Control trong Protective Box Light.
