import { useState } from 'react';
import { HelpCircle, Mail, Phone, MessageSquare, ChevronDown, ChevronUp, CheckCircle2 } from 'lucide-react';
import Button from '../../components/common/Button';
import Input from '../../components/common/Input';
import { useNotification } from '../../context/NotificationContext';

export default function HelpSupport() {
  const { addToast } = useNotification();
  const [activeFaq, setActiveFaq] = useState(null);
  const [ticketSent, setTicketSent] = useState(false);
  const [formData, setFormData] = useState({ subject: '', message: '' });

  const faqs = [
    {
      q: 'How does PARKit detect parking availability in Mysore?',
      a: 'PARKit connects to overhead camera vision systems installed at registered parking hubs in Mysore, classifying slots as Available (Green), Occupied (Red), or Uncertain (Yellow).',
    },
    {
      q: 'What does an "Uncertain" parking slot mean?',
      a: 'An Uncertain slot indicates visual occlusion or low confidence. PARKit marks it yellow for owner review and excludes it from available space counts.',
    },
    {
      q: 'How do I book at a parking hub using QR?',
      a: 'Scan the printed Location QR code at the parking site (via the Scan Location QR screen or your phone camera) to open that hub, choose an available green slot, select duration, and complete checkout to receive your Booking ID.',
    },
    {
      q: 'Which payment methods are supported in India?',
      a: 'PARKit supports UPI (Google Pay, PhonePe, Paytm, BHIM), Debit/Credit cards, Net Banking, and Stripe Test Checkout.',
    },
  ];

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!formData.subject || !formData.message) return;
    setTicketSent(true);
    addToast('Support ticket submitted successfully.', 'success');
    setFormData({ subject: '', message: '' });
  };

  return (
    <div className="max-w-4xl mx-auto space-y-6 animate-fade-in">
      <div>
        <h2 className="text-2xl font-extrabold text-[#09090B]">Help &amp; Support</h2>
        <p className="text-xs text-[#71717A] mt-0.5">
          Frequently asked questions and driver assistance.
        </p>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <div className="bg-white p-5 rounded-2xl border border-[#E5E7EB] shadow-xs flex items-center gap-4">
          <div className="p-3 rounded-xl bg-[#F3F4F6] text-[#09090B]">
            <Phone className="w-5 h-5" />
          </div>
          <div>
            <h4 className="font-bold text-sm text-[#09090B]">Customer Helpline</h4>
            <p className="text-xs text-[#71717A] mt-0.5">+91 1800 727 548 (Toll Free)</p>
            <span className="text-[10px] text-[#16A34A] font-semibold">Available 24x7</span>
          </div>
        </div>

        <div className="bg-white p-5 rounded-2xl border border-[#E5E7EB] shadow-xs flex items-center gap-4">
          <div className="p-3 rounded-xl bg-[#F3F4F6] text-[#09090B]">
            <Mail className="w-5 h-5" />
          </div>
          <div>
            <h4 className="font-bold text-sm text-[#09090B]">Email Support</h4>
            <p className="text-xs text-[#71717A] mt-0.5">support@parkit.in</p>
            <span className="text-[10px] text-[#09090B] font-semibold">Replies within 2 hours</span>
          </div>
        </div>
      </div>

      <div className="bg-white p-6 rounded-2xl border border-[#E5E7EB] shadow-xs space-y-4">
        <div className="flex items-center gap-2 pb-3 border-b border-[#E5E7EB]">
          <HelpCircle className="w-4 h-4 text-[#09090B]" />
          <h3 className="font-bold text-base text-[#09090B]">Frequently Asked Questions</h3>
        </div>

        <div className="space-y-2.5">
          {faqs.map((faq, idx) => {
            const isOpen = activeFaq === idx;
            return (
              <div key={idx} className="border border-[#E5E7EB] rounded-xl overflow-hidden">
                <button
                  type="button"
                  onClick={() => setActiveFaq(isOpen ? null : idx)}
                  className="w-full p-4 flex items-center justify-between text-left bg-[#F6F6F6] hover:bg-[#F3F4F6] transition-colors cursor-pointer"
                >
                  <span className="font-semibold text-xs text-[#09090B]">{faq.q}</span>
                  {isOpen ? (
                    <ChevronUp className="w-4 h-4 text-[#09090B] shrink-0" />
                  ) : (
                    <ChevronDown className="w-4 h-4 text-[#71717A] shrink-0" />
                  )}
                </button>
                {isOpen && (
                  <div className="p-4 bg-white text-xs text-[#52525B] leading-relaxed border-t border-[#E5E7EB]">
                    {faq.a}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </div>

      <div className="bg-white p-6 rounded-2xl border border-[#E5E7EB] shadow-xs space-y-4">
        <div className="flex items-center gap-2 pb-3 border-b border-[#E5E7EB]">
          <MessageSquare className="w-4 h-4 text-[#09090B]" />
          <h3 className="font-bold text-base text-[#09090B]">Send Support Request</h3>
        </div>

        {ticketSent ? (
          <div className="p-4 rounded-xl bg-emerald-50 border border-emerald-200 text-xs text-emerald-800 space-y-1">
            <div className="flex items-center gap-2 font-bold text-emerald-900">
              <CheckCircle2 className="w-4 h-4 text-emerald-600" />
              <span>Support Request Received</span>
            </div>
            <p>Our Mysore support team will respond shortly.</p>
            <button
              type="button"
              onClick={() => setTicketSent(false)}
              className="text-[#09090B] font-semibold hover:underline mt-2 inline-block cursor-pointer"
            >
              Submit another inquiry
            </button>
          </div>
        ) : (
          <form onSubmit={handleSubmit} className="space-y-4 text-xs">
            <Input
              label="Subject / Topic"
              value={formData.subject}
              onChange={(e) => setFormData({ ...formData, subject: e.target.value })}
              placeholder="e.g. Issue with parking bay update in Gokulam"
              required
            />

            <div>
              <label className="block text-xs font-semibold text-[#09090B] mb-1.5">
                Detailed Message
              </label>
              <textarea
                rows={4}
                value={formData.message}
                onChange={(e) => setFormData({ ...formData, message: e.target.value })}
                placeholder="Describe your issue or feedback..."
                required
                className="w-full px-3.5 py-2.5 rounded-xl text-xs bg-[#F3F4F6] focus:bg-white border border-transparent focus:border-black text-[#09090B] placeholder-[#71717A] focus:outline-none"
              />
            </div>

            <div className="flex justify-end">
              <Button type="submit" variant="primary" size="md">
                Submit Request
              </Button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
}
