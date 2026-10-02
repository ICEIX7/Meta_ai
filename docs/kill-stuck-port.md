# วิธีปิดโปรเซสที่ค้างพอร์ต

คู่มือนี้ใช้กับ macOS และ Linux โดยให้แทน `8000` ด้วยพอร์ตที่ต้องการปิด

## วิธีเร็วที่สุด

ดูว่าโปรเซสใดกำลังใช้พอร์ต:

```bash
lsof -nP -iTCP:8000 -sTCP:LISTEN
```

ปิดโปรเซสแบบปกติ:

```bash
kill $(lsof -tiTCP:8000 -sTCP:LISTEN)
```

ตรวจว่าพอร์ตว่างแล้ว:

```bash
lsof -nP -iTCP:8000 -sTCP:LISTEN
```

ถ้าไม่มีผลลัพธ์ แปลว่าพอร์ตว่างแล้ว

## ถ้ายังปิดไม่ลง

รอสัก 2-3 วินาที แล้วบังคับปิด:

```bash
kill -9 $(lsof -tiTCP:8000 -sTCP:LISTEN)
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
kill $(lsof -tiTCP:8000 -sTCP:LISTEN)
```

### Frontend preview: พอร์ต 3000

```bash
kill $(lsof -tiTCP:3000 -sTCP:LISTEN)
```

### Chrome remote debugging: พอร์ต 9222

```bash
kill $(lsof -tiTCP:9222 -sTCP:LISTEN)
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

