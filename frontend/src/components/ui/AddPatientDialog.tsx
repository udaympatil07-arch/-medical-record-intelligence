import { useState, type FormEvent } from 'react';
import { ShieldAlert, UserPlus } from 'lucide-react';
import { useMediTrace } from '@/context/MediTraceContext';
import { Button } from '@/components/ui/Button';
import { Dialog } from '@/components/ui/Dialog';
import { Input, Select } from '@/components/ui/FormControls';
import { useToast } from '@/components/ui/Toast';

interface AddPatientDialogProps {
  open: boolean;
  onClose: () => void;
  onCreated?: (patientId: string) => void;
}

export function AddPatientDialog({ open, onClose, onCreated }: AddPatientDialogProps) {
  const { createPatient } = useMediTrace();
  const { pushToast } = useToast();

  const [fullName, setFullName] = useState('');
  const [dateOfBirth, setDateOfBirth] = useState('1980-01-15');
  const [gender, setGender] = useState('Female');
  const [customPatientId, setCustomPatientId] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setErrorMessage(null);
    if (!fullName.trim()) {
      setErrorMessage('Patient full name is required.');
      return;
    }
    if (!dateOfBirth) {
      setErrorMessage('Date of birth is required.');
      return;
    }

    setSubmitting(true);
    try {
      const created = await createPatient({
        patientId: customPatientId.trim() || undefined,
        fullName: fullName.trim(),
        dateOfBirth,
        gender,
      });
      pushToast({
        tone: 'success',
        title: `Patient created: ${created.name}`,
        description: `Chart ID ${created.id} is ready for document uploads.`,
      });
      setFullName('');
      setCustomPatientId('');
      onCreated?.(created.id);
      onClose();
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : 'Unable to create patient.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Dialog
      open={open}
      onClose={onClose}
      title="Create Patient Chart"
      description="Create a new patient record in the backend database to upload documents and run reconciliation."
      size="md"
    >
      <form onSubmit={(e) => void handleSubmit(e)} className="space-y-4">
        <div className="flex items-start gap-2 rounded-lg border border-[#F3D7A4] bg-[#FFF4E0] px-3 py-2.5 text-xs text-[#7D4A00]">
          <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-[#B26A00]" aria-hidden="true" />
          <span>
            <strong>Synthetic or de-identified data only:</strong> Do not enter real patient names, SSNs, or Protected Health Information.
          </span>
        </div>

        <Input
          label="Full Name (Synthetic / De-identified)"
          placeholder="e.g., Jordan Patel"
          value={fullName}
          onChange={(e) => setFullName(e.target.value)}
          required
        />

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <Input
            label="Date of Birth"
            type="date"
            value={dateOfBirth}
            onChange={(e) => setDateOfBirth(e.target.value)}
            required
          />
          <Select label="Gender" value={gender} onChange={(e) => setGender(e.target.value)}>
            <option value="Female">Female</option>
            <option value="Male">Male</option>
            <option value="Other">Other</option>
          </Select>
        </div>

        <Input
          label="Custom Patient ID (Optional)"
          placeholder="Auto-generated if left blank (e.g., PAT-101)"
          value={customPatientId}
          onChange={(e) => setCustomPatientId(e.target.value)}
        />

        {errorMessage ? (
          <p role="alert" className="rounded-lg border border-[#F5C2BF] bg-[#FDECEA] px-3 py-2 text-xs text-[#9E1C1C]">
            {errorMessage}
          </p>
        ) : null}

        <div className="flex items-center justify-end gap-2 pt-2">
          <Button type="button" variant="secondary" size="md" onClick={onClose} disabled={submitting}>
            Cancel
          </Button>
          <Button
            type="submit"
            variant="primary"
            size="md"
            disabled={submitting}
            icon={<UserPlus className="h-4 w-4" />}
          >
            {submitting ? 'Creating…' : 'Create Patient'}
          </Button>
        </div>
      </form>
    </Dialog>
  );
}
