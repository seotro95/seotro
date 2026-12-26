export const videoReady=text=>/(?:^|\n)\s*(?:your (?:(?:new|generated) )?(?:video|clip) is (?:ready|complete|done)\b|here(?: is|'s|’s) (?:your|the) (?:(?:new|generated) )?(?:video|clip)\b|video của bạn đã (?:sẵn sàng|hoàn tất))/i.test(String(text||''));
export const VIDEO_WEEKLY_LIMIT = 'MUSE_VIDEO_WEEKLY_LIMIT';
export const VIDEO_WEEKLY_LIMIT_QUEUED = 'MUSE_VIDEO_WEEKLY_LIMIT_QUEUED';

export function videoWeeklyLimit(text) {
  return /\b(?:your|the) video(?: generation)? (?:limit|quota) for the (?:last|past) 7 days (?:has been reached|was reached|is exhausted)\b|\b(?:your|the) weekly video(?: generation)? (?:limit|quota) (?:has been reached|was reached|is exhausted)\b|\b(?:you(?:'ve|’ve| have) reached|you(?:'ve|’ve| have) exhausted) (?:your|the) weekly video(?: generation)? (?:limit|quota)\b|đã (?:chạm|đạt|hết) (?:hạn mức|giới hạn) tạo video (?:trong )?7 ngày/i.test(String(text||''));
}

export function videoLimitCode(text) {
  const value=String(text||'').replace(/\s+/g,' ');
  if(videoWeeklyLimit(value)||/đã hết lượt tạo video (?:trong )?(?:tuần này|7 ngày)|you(?:'ve|’ve| have) (?:hit|reached) your (?:7-day|weekly) video (?:generation )?limit/i.test(value))return VIDEO_WEEKLY_LIMIT;
  if(/\byou(?:'ve|’ve| have) (?:hit|reached|exhausted|used up) (?:all )?your (?:daily |monthly )?video (?:generation |creation )?(?:quota|limit|credits)\b(?! (?:for )?(?:concurrent|parallel|at a time))|\byour (?:daily |monthly )?video (?:generation |creation )?(?:quota|limit) (?:has been reached|is exhausted)|\byou (?:have no|have 0) video generations? (?:remaining|left)|(?:đã hết|không còn) (?:số )?lượt tạo video|đã (?:đạt|chạm) (?:giới hạn|hạn mức) tạo video(?! đồng thời)/i.test(value))return 'MUSE_VIDEO_LIMIT';
  return null;
}

export function actualVideoDetails(text) {
  const completion=String(text||'').split(/\n\s*\n/).filter(videoReady).at(-1);
  if(!completion)return {};
  const durations=new Set([...completion.matchAll(/\b(\d{1,3}(?:\.\d+)?)\s*(?:seconds?|secs?|giây)\b/gi)].map(match=>Number(match[1])));
  const sizes=new Set([...completion.matchAll(/\b(\d{3,4})\s*[x×]\s*(\d{3,4})\b/gi)].map(match=>match[1]+'x'+match[2]));
  const [width,height]=sizes.size===1?[...sizes][0].split('x').map(Number):[];
  return {duration:durations.size===1?[...durations][0]:undefined,width,height};
}
// Only classify completed assistant replies, never the submitted scene prompt.
// A visible user message acknowledges delivery; it is not a render/job receipt.
export function replyProblem(text) {
  const value=String(text||'').replace(/\bMUSE_[a-f0-9]{32}\b/g,'')
    // Model metadata is often unavailable even for a successfully delivered video.
    .replace(/\b(?:I\s+)?(?:can[’']t|cannot|am unable to)\s+(?:confirm|verify|identify|guarantee)\b(?:[^.!?\n]|\.(?=\d)){0,110}\bmodel\b/gi,'').trim();
  if(!value)return null;
  if(/(?:could not|couldn[’']t|was not|wasn[’']t) (?:be )?(?:generated|created|rendered)|no (?:image |video |output )?file was created|(?:tạo|kết xuất) (?:ảnh|video)[\s\S]{0,30}không thành công/i.test(value))return 'MUSE_GENERATION_REFUSED';
  const started=/\bI(?:'ve| have)? (?:already )?(?:started|begun) (?:generating|creating)|\bgeneration (?:has started|is (?:now )?in progress)|(?:tôi )?đã bắt đầu tạo (?:video|ảnh)|đang tạo (?:video|ảnh)/i.test(value);
  if(started&&!/failed|error|quota|insufficient|bị lỗi|không thành công/i.test(value))return null;
  if(/too many (?:active|parallel|simultaneous)|only one (?:generation|request|video)[\s\S]{0,35}at (?:a|one) time|already (?:generating|processing)[\s\S]{0,50}(?:wait|finish)|chỉ (?:được|có thể)[\s\S]{0,35}một[\s\S]{0,35}(?:mỗi lần|tại một thời điểm)/i.test(value))return 'MUSE_PARALLEL_LIMIT';
  if(/(?:please|could you|can you)\s+(?:clarify|provide|describe|explain)|(?:don't|do not|cannot|can't)\s+understand|vui lòng\s*(?:mô tả|làm rõ|cung cấp)|không\s*hiểu/i.test(value))return 'MUSE_PROMPT_CLARIFICATION';
  if(/(?:would you like|shall I|should I|do you want me to)|(?:please|need (?:you )?to)\s+confirm|(?:bạn có muốn|bạn muốn tôi|vui lòng xác nhận|cần bạn xác nhận|hãy xác nhận)/i.test(value))return 'MUSE_ACTION_REQUIRED';
  if(!started&&/(?:can't|cannot|unable to|not able to|do not have access to|don't have access to)[\s\S]{0,100}(?:generat|creat|render|video|image)|(?:không thể|không hỗ trợ|chưa hỗ trợ|không có quyền)[\s\S]{0,100}(?:tạo|video|hình ảnh|mô hình)|(?:model|mô hình)[\s\S]{0,70}(?:unavailable|not available|not supported|không có sẵn|không khả dụng)/i.test(value))return 'MUSE_GENERATION_REFUSED';
  if(/(?:quota|credit|balance)[\s\S]{0,70}(?:exhausted|insufficient|not enough)|(?:insufficient|not enough)[\s\S]{0,50}(?:credit|balance)|(?:không đủ|hết)[\s\S]{0,30}(?:credit|tín dụng|số dư)/i.test(value))return 'MUSE_GENERATION_REFUSED';
  return null;
}

export function replyPreview(text) {
  return String(text||'').replace(/\bMUSE_[a-f0-9]{32}\b/g,'[mã cảnh]').replace(/studio-request-[a-f0-9-]+/g,'[mã gửi]')
    .replace(/(?:https?:\/\/|blob:)[^\s<>"']+/gi,'[đường dẫn]')
    .replace(/[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}/gi,'[email]').slice(-1600);
}
