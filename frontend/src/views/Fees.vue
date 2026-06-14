<template>
  <div class="split-layout">
    <section class="panel form-panel">
      <h2>费用标准</h2>
      <form @submit.prevent="saveFeeType" class="form-grid">
        <label>费用名称<input v-model="feeForm.name" required placeholder="物业费" /></label>
        <label>计费方式
          <select v-model="feeForm.billing_method">
            <option value="fixed">固定金额</option>
            <option value="area">按面积</option>
          </select>
        </label>
        <label>金额/单价<input v-model.number="feeForm.amount" type="number" min="0" step="0.01" required /></label>
        <label>周期
          <select v-model="feeForm.cycle">
            <option value="monthly">月度</option>
            <option value="quarterly">季度</option>
            <option value="yearly">年度</option>
          </select>
        </label>
        <button type="submit">保存标准</button>
      </form>

      <h2>批量生成账单</h2>
      <form @submit.prevent="previewGenerate" class="form-grid">
        <label>费用类型
          <select v-model="generateForm.fee_type" required>
            <option value="" disabled>请选择</option>
            <option v-for="fee in feeTypes" :key="fee.id" :value="fee.id">{{ fee.name }}</option>
          </select>
        </label>
        <label>账期<input v-model="generateForm.period" required placeholder="2026-06" /></label>
        <label>截止日期<input v-model="generateForm.due_date" type="date" required /></label>
        <button type="submit">预览并生成账单</button>
      </form>
      <p v-if="message" :class="['notice', messageType]">{{ message }}</p>
    </section>

    <section class="panel">
      <div class="panel-head">
        <h2>费用标准</h2>
        <button @click="load">刷新</button>
      </div>
      <DataTable :columns="feeColumns" :rows="feeTypes" />

      <div class="panel-head section-gap">
        <h2>账单列表</h2>
      </div>
      <DataTable :columns="billColumns" :rows="bills">
        <template #cell-status="{ row }"><StatusBadge :status="row.status" /></template>
        <template #cell-amount="{ row }">¥{{ Number(row.amount).toFixed(2) }}</template>
      </DataTable>
    </section>

    <div v-if="showPreview" class="modal-overlay" @click.self="closePreview">
      <div class="modal">
        <div class="modal-header">
          <h2>账单生成预览</h2>
          <button class="close-btn" @click="closePreview">×</button>
        </div>
        <div class="modal-body">
          <div class="preview-summary">
            <div class="summary-card generate">
              <span class="label">将生成</span>
              <strong>{{ previewData.summary.to_generate_count }} 条</strong>
              <small>预计应收 ¥{{ Number(previewData.summary.total_amount).toFixed(2) }}</small>
            </div>
            <div class="summary-card skip">
              <span class="label">将跳过</span>
              <strong>{{ previewData.summary.to_skip_count }} 条</strong>
            </div>
            <div class="summary-card warning">
              <span class="label">金额异常</span>
              <strong>{{ previewData.summary.abnormal_count }} 条</strong>
            </div>
          </div>

          <div class="preview-section" v-if="previewData.to_generate.length > 0">
            <h3 class="section-title generate-title">
              <span class="dot"></span>将生成的账单 ({{ previewData.to_generate.length }})
            </h3>
            <div class="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>房屋</th>
                    <th>业主</th>
                    <th>面积(㎡)</th>
                    <th>费用</th>
                    <th>账期</th>
                    <th>应收金额</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="item in previewData.to_generate" :key="item.room_id">
                    <td>{{ item.room_label }}</td>
                    <td>{{ item.owner_name }}</td>
                    <td>{{ Number(item.area).toFixed(2) }}</td>
                    <td>{{ item.fee_name }}</td>
                    <td>{{ item.period }}</td>
                    <td class="amount">¥{{ Number(item.amount).toFixed(2) }}</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>

          <div class="preview-section" v-if="previewData.to_skip.length > 0">
            <h3 class="section-title skip-title">
              <span class="dot"></span>将跳过的房屋 ({{ previewData.to_skip.length }})
            </h3>
            <div class="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>房屋</th>
                    <th>业主</th>
                    <th>面积(㎡)</th>
                    <th>跳过原因</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="item in previewData.to_skip" :key="item.room_id">
                    <td>{{ item.room_label }}</td>
                    <td>{{ item.owner_name }}</td>
                    <td>{{ Number(item.area).toFixed(2) }}</td>
                    <td class="skip-reason">{{ item.skip_reason }}</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>

          <div class="preview-section" v-if="previewData.abnormal_amount.length > 0">
            <h3 class="section-title warning-title">
              <span class="dot"></span>金额异常的房屋 ({{ previewData.abnormal_amount.length }})
            </h3>
            <div class="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>房屋</th>
                    <th>业主</th>
                    <th>面积(㎡)</th>
                    <th>费用</th>
                    <th>应收金额</th>
                    <th>异常说明</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="item in previewData.abnormal_amount" :key="item.room_id">
                    <td>{{ item.room_label }}</td>
                    <td>{{ item.owner_name }}</td>
                    <td>{{ Number(item.area).toFixed(2) }}</td>
                    <td>{{ item.fee_name }}</td>
                    <td class="amount abnormal">¥{{ Number(item.amount).toFixed(2) }}</td>
                    <td class="warning-text">
                      <div v-for="(warning, idx) in item.warnings" :key="idx">{{ warning }}</div>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
            <p class="notice">
              提示：金额异常的房屋不会自动生成账单，请先核实房屋信息后再操作。
            </p>
          </div>
        </div>
        <div class="modal-footer">
          <p v-if="previewData.summary.to_generate_count === 0" class="empty-hint">无可生成的账单，请检查房屋状态</p>
          <button class="btn-secondary" @click="closePreview">取消</button>
          <button class="btn-primary" @click="confirmGenerate" :disabled="isGenerating || previewData.summary.to_generate_count === 0">
            {{ isGenerating ? '生成中...' : '确认生成' }}
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from "vue";
import { propertyApi } from "../api/property";
import DataTable from "../components/DataTable.vue";
import StatusBadge from "../components/StatusBadge.vue";

const feeTypes = ref([]);
const bills = ref([]);
const message = ref("");
const messageType = ref("");
const feeForm = reactive({ name: "", billing_method: "fixed", amount: 0, cycle: "monthly" });
const generateForm = reactive({ fee_type: "", period: "2026-06", due_date: "2026-06-30" });
const showPreview = ref(false);
const isGenerating = ref(false);
const previewData = ref({
  to_generate: [],
  to_skip: [],
  abnormal_amount: [],
  summary: {
    total_rooms: 0,
    to_generate_count: 0,
    to_skip_count: 0,
    abnormal_count: 0,
    total_amount: "0.00",
  },
});

const feeColumns = [
  { key: "name", label: "名称" },
  { key: "billing_method", label: "计费方式" },
  { key: "amount", label: "金额/单价" },
  { key: "cycle", label: "周期" }
];
const billColumns = [
  { key: "bill_no", label: "账单编号" },
  { key: "room_label", label: "房屋" },
  { key: "owner_name", label: "业主" },
  { key: "fee_name", label: "费用" },
  { key: "period", label: "账期" },
  { key: "amount", label: "金额" },
  { key: "status", label: "状态" }
];

async function load() {
  [feeTypes.value, bills.value] = await Promise.all([propertyApi.listFeeTypes(), propertyApi.listBills()]);
}

async function saveFeeType() {
  await propertyApi.createFeeType({ ...feeForm });
  Object.assign(feeForm, { name: "", billing_method: "fixed", amount: 0, cycle: "monthly" });
  await load();
}

async function previewGenerate() {
  message.value = "";
  messageType.value = "";
  try {
    previewData.value = await propertyApi.previewBills({ ...generateForm });
    showPreview.value = true;
  } catch (error) {
    messageType.value = "error";
    message.value = "预览加载失败：" + (error.response?.data?.detail || error.message || "请稍后重试");
  }
}

function closePreview() {
  showPreview.value = false;
}

async function confirmGenerate() {
  if (isGenerating.value) return;
  if (previewData.value.summary.to_generate_count === 0) return;
  isGenerating.value = true;
  try {
    const result = await propertyApi.generateBills({ ...generateForm });
    let msg = `已生成 ${result.created_count} 条，跳过 ${result.skipped_count} 条`;
    if (result.abnormal_count > 0) {
      msg += `，金额异常 ${result.abnormal_count} 条`;
    }
    message.value = msg;
    messageType.value = "";
    showPreview.value = false;
    await load();
  } finally {
    isGenerating.value = false;
  }
}

onMounted(load);
</script>

<style scoped>
.modal-overlay {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0, 0, 0, 0.5);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 1000;
  padding: 20px;
}

.modal {
  background: #fff;
  border-radius: 8px;
  width: 100%;
  max-width: 1000px;
  max-height: 90vh;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.modal-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 16px 20px;
  border-bottom: 1px solid #e6edf2;
}

.modal-header h2 {
  margin: 0;
  font-size: 18px;
}

.close-btn {
  background: transparent;
  color: #687684;
  font-size: 24px;
  padding: 0;
  min-width: 36px;
  min-height: 36px;
}

.close-btn:hover {
  background: #f6f8fa;
  color: #1f2933;
}

.modal-body {
  flex: 1;
  overflow-y: auto;
  padding: 20px;
}

.modal-footer {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  padding: 16px 20px;
  border-top: 1px solid #e6edf2;
}

.btn-secondary {
  background: #fff;
  color: #52606d;
  border: 1px solid #cbd5df;
}

.btn-secondary:hover {
  background: #f6f8fa;
}

.btn-primary {
  background: #146c94;
}

.btn-primary:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.preview-summary {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 14px;
  margin-bottom: 24px;
}

.summary-card {
  border: 1px solid #dce3ea;
  border-left: 4px solid #28a17d;
  border-radius: 8px;
  padding: 16px;
  text-align: center;
}

.summary-card.generate {
  border-left-color: #28a17d;
}

.summary-card.skip {
  border-left-color: #f0b429;
}

.summary-card.warning {
  border-left-color: #e03131;
}

.summary-card .label {
  display: block;
  color: #687684;
  font-size: 13px;
  margin-bottom: 8px;
}

.summary-card strong {
  display: block;
  font-size: 22px;
  color: #1f2933;
}

.summary-card small {
  display: block;
  color: #28a17d;
  margin-top: 6px;
  font-weight: 600;
}

.preview-section {
  margin-bottom: 24px;
}

.section-title {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 15px;
  margin: 0 0 12px;
  padding-bottom: 8px;
  border-bottom: 2px solid #e6edf2;
}

.section-title .dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #28a17d;
}

.section-title.generate-title {
  border-bottom-color: #b8e0c9;
}

.section-title.generate-title .dot {
  background: #28a17d;
}

.section-title.skip-title {
  border-bottom-color: #ffe08a;
}

.section-title.skip-title .dot {
  background: #f0b429;
}

.section-title.warning-title {
  border-bottom-color: #ffc9c9;
}

.section-title.warning-title .dot {
  background: #e03131;
}

.amount {
  font-weight: 600;
  color: #147050;
}

.amount.abnormal {
  color: #e03131;
}

.skip-reason {
  color: #8a5a00;
  background: #fff3d8;
  padding: 4px 8px;
  border-radius: 4px;
  display: inline-block;
}

.warning-text {
  color: #e03131;
}

.warning-text div {
  margin-bottom: 2px;
}

.notice.error {
  color: #e03131;
  background: #fff5f5;
  padding: 8px 12px;
  border-radius: 4px;
  border-left: 3px solid #e03131;
}

.empty-hint {
  flex: 1;
  margin: 0;
  color: #e03131;
  font-size: 13px;
}

@media (max-width: 768px) {
  .preview-summary {
    grid-template-columns: 1fr;
  }

  .modal {
    max-height: 95vh;
  }
}
</style>
