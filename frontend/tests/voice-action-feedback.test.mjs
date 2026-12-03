import test from "node:test";
import assert from "node:assert/strict";
import { canExecuteVoiceAction, voiceActionFeedback, isMedicalReferenceOnly } from "../lib/voice-action-feedback.ts";

const result = (overrides={}) => ({ command:"เปิด Calculator", ok:true, context:{}, actions:[{type:"desktop.open_app"}], results:[], ...overrides });
test('medical narration preserves education and warning signs instead of browser success status',()=>{
 const health=result({intent:{intent:'medical_reference'},actions:[{type:'browser.navigate_to_url',input:{purpose:'medical_references'}}]});
 const response='ภูมิแพ้เกิดจากภูมิคุ้มกัน การดูแลคือหลีกเลี่ยงสิ่งกระตุ้น ควรพบแพทย์หากเป็นซ้ำ ถ้าหายใจลำบากให้ไปฉุกเฉิน';
 assert.equal(isMedicalReferenceOnly(health),true);
 assert.equal(voiceActionFeedback(health,response).text,response);
 const failedPage={...health,results:[{status:'failed',error:'browser_unavailable'}]};
 assert.ok(voiceActionFeedback(failedPage,response).text.startsWith(response));
 assert.match(voiceActionFeedback(failedPage,response).text,/ยังเปิดหน้าแหล่งอ้างอิงไม่ได้/);
 assert.equal(isMedicalReferenceOnly({...health,actions:[...health.actions,{type:'browser.type'}]}),false);
 assert.equal(voiceActionFeedback({...health,actions:[{...health.actions[0],status:'pending_approval'}]},response).kind,'approval');
});
test("a plan, successful status or prose is never proof of completed work", () => {
  assert.equal(voiceActionFeedback(result(), "เปิดสำเร็จแล้วค่ะ").kind,"unverified");
  assert.equal(voiceActionFeedback(result({results:[{status:"success",output:"done"}]}),"เสร็จแล้ว").kind,"unverified");
});
test("a verified observable postcondition can be narrated as success", () => {
  const verified = {status:"success",verification:{passed:true,evidence_level:"action_postcondition",action:"desktop.open_app"}};
  assert.equal(voiceActionFeedback(result({results:[verified]}),"เปิดแล้ว").kind,"verified");
  assert.equal(voiceActionFeedback(result({results:[{...verified,verification:{...verified.verification,passed:false}}]}),"เปิดแล้ว").kind,"unverified");
});

test('music speech uses observed playing title, never the requested or search title',()=>{
 const music=result({actions:[{type:'browser.navigate_to_url',input:{musicRequest:true,query:'Lost Stars',title:'Unverified search title'}}]});
 const proof={status:'success',verification:{passed:true,action:'browser.navigate_to_url',evidence_level:'action_postcondition',playbackStarted:true,musicTitle:'Adam Levine - Lost Stars',musicVideoId:'abc123DEF45'}};
 assert.equal(voiceActionFeedback({...music,results:[proof]},'เปิดแล้ว').text,'กำลังเล่นเพลง Adam Levine - Lost Stars แล้วค่ะ');
 for(const action of ['browser.media_next','browser.media_previous'])assert.match(voiceActionFeedback({...music,actions:[{type:action,input:{}}],results:[{...proof,verification:{...proof.verification,action}}]},'ส่งคำสั่งแล้ว').text,/Adam Levine - Lost Stars/);
 for(const patch of [{playbackStarted:false},{musicTitle:''},{musicVideoId:''},{passed:false}]){
  const feedback=voiceActionFeedback({...music,results:[{...proof,verification:{...proof.verification,...patch}}]},'เปิดเพลง Lost Stars แล้ว');
  assert.equal(feedback.kind,'unverified');assert.doesNotMatch(feedback.text,/กำลังเล่นเพลง/);
 }
});
test("pending approvals block client execution and speak waiting, never success", () => {
  for (const action of [{type:"desktop.close_app",status:"pending_approval"},{type:"browser.type",requires_approval:true}]) {
    assert.equal(canExecuteVoiceAction(action),false);
    assert.equal(voiceActionFeedback(result({actions:[action]}),"เรียบร้อย").kind,"approval");
  }
});
test("ambiguous targets and failed tools get spoken without an action-success claim", () => {
  assert.equal(voiceActionFeedback(result({ok:false,error:"clarification_required"}),"ต้องการแท็บไหนคะ").text,"ต้องการแท็บไหนคะ");
  assert.equal(voiceActionFeedback(result({results:[{status:"failed",error:"target_changed"}]}),"เสร็จแล้ว").kind,"failed");
  assert.equal(voiceActionFeedback(result({results:[{status:"failed",verification:{status:"needs_clarification",question:"ต้องการควบคุมแท็บไหนคะ"}}]}),"เปิดแล้ว").text,"ต้องการควบคุมแท็บไหนคะ");
});
