import { requestAutomation } from './api';

export type TableInspection = {headers:string[]; sheets:string[]; sheet:string; row_count:number; sample:Record<string,string>[]};
export type PreparedBatch = {id:string; name:string; target:string; status:string; counts:{total:number;prepared:number;needs_attention:number;completed:number}; rows:{number:number;key:string;fields:Record<string,string>;status:string;errors:string[]}[]};
export type TableUpload = {filename:string;content_base64:string;sheet?:string};
export const inspectTable = (upload:TableUpload) => requestAutomation<TableInspection>('/inspect','POST',upload);
export const prepareTable = (data:TableUpload & {chat_id:string;name:string;target:string;key_column:string;mapping:Record<string,string>}) => requestAutomation<PreparedBatch>('/prepare','POST',data);
export const listPreparedBatches = (chat:string) => requestAutomation<{batches:PreparedBatch[]}>(`/batches?chat_id=${encodeURIComponent(chat)}`);
export const deletePreparedBatch = (chat:string,id:string) => requestAutomation(`/batches/${encodeURIComponent(id)}?chat_id=${encodeURIComponent(chat)}`,'DELETE');
export const deleteChatBatches = (chat:string) => requestAutomation(`/batches?chat_id=${encodeURIComponent(chat)}`,'DELETE');

export async function tableUpload(file:File):Promise<TableUpload> {
  if (!file.size || file.size > 2_000_000 || !/\.(csv|xlsx)$/i.test(file.name)) throw new Error('เลือก CSV หรือ XLSX ไม่เกิน 2 MB ค่ะ');
  const content_base64 = await new Promise<string>((resolve,reject)=>{
    const reader=new FileReader();
    reader.onerror=()=>reject(new Error('อ่านไฟล์ไม่ได้ค่ะ'));
    reader.onload=()=>resolve(String(reader.result).split(',')[1]);
    reader.readAsDataURL(file);
  });
  return {filename:file.name,content_base64};
}
