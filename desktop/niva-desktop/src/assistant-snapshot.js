const path = require('node:path');

function safeProjectLabel(evidence = []) {
  const item = evidence.find(value => value && (value.path || value.url));
  if (!item) return null;
  if (item.path) return { source: item.source, label: path.basename(String(item.path).replace(/\/$/, '')) || 'โปรเจกต์ที่เปิดอยู่' };
  try {
    const url = new URL(item.url);
    return { source: item.source, label: url.pathname.split('/').filter(Boolean).slice(0, 2).join('/') || url.hostname };
  } catch { return null; }
}

function composeAssistantSnapshot({ routine, reminders = [], plans = [], desktop = {}, modelRoles = null, presence = null, privacy = {} }, now = Date.now()) {
  const pendingReminders = reminders.filter(item => item.status === 'pending').slice(0, 8);
  const upcomingPlans = plans.filter(item => item.status !== 'cancelled' && Number(item.endAt) >= now).sort((a, b) => a.startAt - b.startAt).slice(0, 8);
  const currentWork = safeProjectLabel(desktop.projectEvidence);
  return {
    observedAt: new Date(now).toISOString(),
    today: {
      pendingReminderCount: pendingReminders.length,
      nextReminder: pendingReminders.sort((a, b) => a.dueAt - b.dueAt)[0] || null,
      upcomingPlanCount: upcomingPlans.length,
      nextPlan: upcomingPlans[0] || null,
    },
    work: {
      foregroundApp: desktop.appName || routine?.currentApp || null,
      currentProject: currentWork,
      evidenceFresh: desktop.available === true && desktop.redacted !== true,
      limitation: currentWork ? 'ชื่อมาจากโปรเจกต์ที่ระบบปฏิบัติการสังเกตได้ ไม่ยืนยันว่าเป็นงานที่กำลังแก้' : 'ยังไม่มีหลักฐานโปรเจกต์ปัจจุบัน',
    },
    habits: routine?.memory || null,
    interactionRoutine: routine?.interactionRoutine || null,
    models: modelRoles,
    presence,
    privacy: {
      contextAwareness: Boolean(privacy.contextAwareness),
      speechMuted: Boolean(privacy.speechMuted),
      cameraControlledByChat: true,
      cloudTextConfigured: privacy.cloudTextConfigured === true,
      durableRawCommandsStored: false,
    },
    capabilities: {
      verifiedEffects: true,
      projectAgent: true,
      reusableRoutines: true,
      cameraAwareness: true,
      conversationMemory: true,
      acousticDeliveryCues: true,
      proactiveCompanion: true,
      modelRoutingAndFallback: true,
      nivaPresence: true,
    },
    limitations: [
      'แอปที่อยู่ด้านหน้าไม่ใช่หลักฐานว่าไอซ์ทำกิจกรรมนั้นตลอดเวลา',
      'น้ำเสียงเป็นเพียงสัญญาณการพูด ไม่ใช่การวินิจฉัยอารมณ์',
      'เครื่องมือหรือโมเดลที่ตั้งค่าไว้ยังต้องผ่านการตรวจผลจริงในแต่ละงาน',
      'การกระทำภายนอกที่เสี่ยงยังต้องใช้ขอบเขตสิทธิ์เดิม',
    ],
  };
}

function briefingText(snapshot) {
  const parts = ['สวัสดีไอซ์'];
  const { today, work, habits } = snapshot;
  parts.push(`วันนี้มีรายการเตือนที่รออยู่ ${today.pendingReminderCount} รายการ และแผนที่กำลังจะมาถึง ${today.upcomingPlanCount} รายการ`);
  if (today.nextReminder?.message) parts.push(`รายการเตือนถัดไปคือ ${String(today.nextReminder.message).slice(0, 120)}`);
  if (work.currentProject?.label) parts.push(`โปรเจกต์ล่าสุดที่สังเกตได้คือ ${work.currentProject.label}`);
  const frequent = habits?.frequentApps || [];
  if (frequent[0]) parts.push(`ช่วงที่ผ่านมาแอปที่กลับมาใช้บ่อยที่สุดคือ ${frequent[0].appName}`);
  parts.push('ข้อมูลนี้เป็นสิ่งที่สังเกตจากเครื่อง ไม่ใช่ข้อสรุปชีวิตนอกเครื่องนะ');
  return parts.join('ค่ะ ') + 'ค่ะ';
}

module.exports = { composeAssistantSnapshot, briefingText, safeProjectLabel };
