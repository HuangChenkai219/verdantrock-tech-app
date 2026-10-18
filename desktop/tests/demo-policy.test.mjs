import test from 'node:test';
import assert from 'node:assert/strict';
import { demoFeedback, isLocalNavigation } from '../src/desktop/demo-policy.ts';

test('business success cannot claim a real save, export or connection', () => {
  for (const text of ['已保存', '导出成功', '连接测试成功', '已发送邀请']) {
    const result = demoFeedback('success', text);
    assert.equal(result.type, 'info');
    assert.match(result.text, /演示/);
    assert.match(result.text, /未提交|未执行/);
    assert.ok(!result.text.includes(text));
  }
});
test('errors remain errors and all other feedback declares demonstration', () => {
  assert.equal(demoFeedback('error', '请输入名称').type, 'error');
  assert.match(demoFeedback('info', '下载中').text, /演示/);
});
test('info and warning cannot preserve a contradictory business completion receipt', () => {
  for (const type of ['info', 'warning']) for (const text of ['已下载原始数据', '已手动触发一次运行', '已下线其他设备', '已暂停全部任务']) {
    const result = demoFeedback(type, text);
    assert.ok(!result.text.includes(text));
    assert.match(result.text, /未执行/);
  }
});
test('external links and alternate origins cannot navigate the shell', () => {
  const origin = 'http://tauri.localhost';
  assert.equal(isLocalNavigation('http://tauri.localhost/#/leads/tasks', origin), true);
  for (const url of ['https://example.com', 'javascript:alert(1)', 'file:///C:/secret', 'http://tauri.localhost.evil/']) {
    assert.equal(isLocalNavigation(url, origin), false);
  }
});
