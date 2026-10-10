# วิธีปิดโปรเซสที่ค้างพอร์ต

คู่มือนี้ใช้กับ macOS และ Linux โดยให้แทน `8000` ด้วยพอร์ตที่ต้องการปิด

## วิธีเร็วที่สุด

ดูว่าโปรเซสใดกำลังใช้พอร์ต:

```bash
lsof -nP -iTCP:8000 -sTCP:LISTEN
```

ปิดโปรเซสแบบปกติ โดยเช็กก่อนว่ามี PID จริง:

```bash
pids=$(lsof -tiTCP:8000 -sTCP:LISTEN)
[ -n "$pids" ] && kill $pids || echo "พอร์ต 8000 ว่างอยู่"
```

ตรวจว่าพอร์ตว่างแล้ว:

```bash
lsof -nP -iTCP:8000 -sTCP:LISTEN
```

ถ้าไม่มีผลลัพธ์ แปลว่าพอร์ตว่างแล้ว

## ถ้ายังปิดไม่ลง

รอสัก 2-3 วินาที แล้วบังคับปิด:

```bash
pids=$(lsof -tiTCP:8000 -sTCP:LISTEN)
[ -n "$pids" ] && kill -9 $pids || echo "พอร์ต 8000 ว่างอยู่"
```

ใช้ `kill -9` เฉพาะเมื่อคำสั่ง `kill` ปกติไม่สำเร็จ เพราะโปรเซสจะไม่มีโอกาสเก็บงานหรือปิดตัวอย่างเรียบร้อย

## ปิดด้วย PID โดยตรง

จากผลลัพธ์ของ `lsof` ให้ดูคอลัมน์ `PID` เช่น PID คือ `12345`:

```bash
kill 12345
```

ถ้ายังค้าง:

```bash
kill -9 12345
```

## พอร์ตที่ใช้บ่อยใน NIVA

### Backend API: พอร์ต 8000

```bash
pids=$(lsof -tiTCP:8000 -sTCP:LISTEN)
[ -n "$pids" ] && kill $pids || echo "พอร์ต 8000 ว่างอยู่"
```

NIVA Desktop อาจเลือกพอร์ตสำรองตั้งแต่ `8001` ถึง `8010` เมื่อพอร์ต `8000` มี backend รุ่นเก่าค้างอยู่ ตรวจทั้งหมดได้ด้วย:

```bash
for port in {8000..8010}; do
  lsof -nP -iTCP:$port -sTCP:LISTEN
done
```

ปิด backend ที่ค้างอยู่ในช่วงนี้แบบปกติ:

```bash
for port in {8000..8010}; do
  pids=$(lsof -tiTCP:$port -sTCP:LISTEN)
  if [ -n "$pids" ]; then
    echo "กำลังปิดพอร์ต $port (PID: $pids)"
    kill $pids
  fi
done
```

หลังจากนั้นรอ 2-3 วินาที แล้วตรวจอีกครั้ง หากไม่มีผลลัพธ์แปลว่าปิดเรียบร้อย:

```bash
for port in {8000..8010}; do
  lsof -nP -iTCP:$port -sTCP:LISTEN
done
```

### Frontend preview: พอร์ต 3000

```bash
pids=$(lsof -tiTCP:3000 -sTCP:LISTEN)
[ -n "$pids" ] && kill $pids || echo "พอร์ต 3000 ว่างอยู่"
```

### Chrome remote debugging: พอร์ต 9222

```bash
pids=$(lsof -tiTCP:9222 -sTCP:LISTEN)
[ -n "$pids" ] && kill $pids || echo "พอร์ต 9222 ว่างอยู่"
```

## ปิดหลายพอร์ตพร้อมกัน

```bash
for port in 3000 8000 9222; do
  pids=$(lsof -tiTCP:$port -sTCP:LISTEN)
  if [ -n "$pids" ]; then
    kill $pids
    echo "ปิดพอร์ต $port แล้ว"
  else
    echo "พอร์ต $port ว่างอยู่"
  fi
done
```

## ถ้าขึ้น Permission denied

ลองใช้ `sudo` เฉพาะกับโปรเซสที่ไม่ได้เป็นของผู้ใช้ปัจจุบัน:

```bash
sudo kill $(sudo lsof -tiTCP:8000 -sTCP:LISTEN)
```

ก่อนปิดควรตรวจชื่อโปรเซสจาก `lsof` เสมอ เพื่อไม่ให้ปิดบริการอื่นที่บังเอิญใช้พอร์ตเดียวกัน

## เปิด NIVA ใหม่

หลังล้างพอร์ตแล้ว ให้ปิด NIVA Desktop ทั้งหมดและเปิดใหม่ แอปจะเริ่ม backend รุ่นปัจจุบันให้อัตโนมัติ ไม่จำเป็นต้องเปิด `uvicorn` เอง