"use client";

import { useEffect } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { useRouter } from "next/navigation";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { Alert } from "@/components/ui/alert";
import { useAuth } from "@/lib/auth/auth-provider";

/**
 * Sign-in — the auth stand-in. The backend has no auth system yet; it identifies
 * the caller by an X-Actor-Id header (a documented stand-in). This form selects an
 * actor locally so the app is usable end-to-end today.
 */
const schema = z.object({
  name: z.string().min(1, "Enter a display name."),
  role: z.enum(["student", "teacher", "admin", "super_admin"]),
  actorId: z.string().uuid("Enter the actor's UUID (matches an existing backend user)."),
  institutionId: z.string().uuid("Enter the institution UUID that scopes retrieval."),
});

type FormValues = z.infer<typeof schema>;

export default function SignInPage() {
  const router = useRouter();
  const { signIn } = useAuth();
  const {
    register,
    handleSubmit,
    setValue,
    watch,
    formState: { errors, isSubmitting },
  } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      role: "student",
      name: "Test Student",
      actorId: "22222222-2222-2222-2222-222222222222",
      institutionId: "11111111-1111-1111-1111-111111111111",
    },
  });

  const selectedRole = watch("role");

  useEffect(() => {
    if (selectedRole === "student") {
      setValue("name", "Test Student");
      setValue("actorId", "22222222-2222-2222-2222-222222222222");
      setValue("institutionId", "11111111-1111-1111-1111-111111111111");
    } else if (selectedRole === "teacher") {
      setValue("name", "Test Teacher");
      setValue("actorId", "33333333-3333-3333-3333-333333333333");
      setValue("institutionId", "11111111-1111-1111-1111-111111111111");
    } else if (selectedRole === "admin") {
      setValue("name", "Test Admin");
      setValue("actorId", "44444444-4444-4444-4444-444444444444");
      setValue("institutionId", "11111111-1111-1111-1111-111111111111");
    } else if (selectedRole === "super_admin") {
      setValue("name", "Test Super Admin");
      setValue("actorId", "55555555-5555-5555-5555-555555555555");
      setValue("institutionId", "11111111-1111-1111-1111-111111111111");
    }
  }, [selectedRole, setValue]);

  const onSubmit = (values: FormValues) => {
    signIn({
      id: values.actorId,
      name: values.name,
      role: values.role,
      institutionId: values.institutionId,
      isAdmin: values.role === "admin" || values.role === "super_admin",
    });
    router.push("/ask");
  };

  return (
    <main
      id="main"
      className="mx-auto flex min-h-dvh max-w-md flex-col justify-center gap-6 px-6 py-12"
    >
      <div className="flex flex-col gap-1">
        <span className="font-record text-2xl font-semibold tracking-tight text-fg">CampusAtlas</span>
        <p className="text-sm text-fg-muted">Institutional intelligence you can verify.</p>
      </div>

      <Alert variant="info" title="Development sign-in">
        Select a standard test role to automatically populate pre-seeded credentials.
      </Alert>

      <form onSubmit={handleSubmit(onSubmit)} className="flex flex-col gap-4">
        <Field label="Choose Role" required error={errors.role?.message}>
          {({ id }) => (
            <select
              id={id}
              className="w-full rounded-[var(--radius-md)] border border-line bg-surface px-3 py-2 text-sm text-fg focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
              {...register("role")}
            >
              <option value="student">Student</option>
              <option value="teacher">Teacher</option>
              <option value="admin">Administrator</option>
              <option value="super_admin">Super Administrator</option>
            </select>
          )}
        </Field>

        <Field label="Display name" required error={errors.name?.message}>
          {({ id, describedBy, invalid }) => (
            <Input id={id} aria-describedby={describedBy} invalid={invalid} autoComplete="name" {...register("name")} />
          )}
        </Field>

        <Field
          label="Actor ID"
          required
          helper="UUID matching an existing backend user."
          error={errors.actorId?.message}
        >
          {({ id, describedBy, invalid }) => (
            <Input id={id} aria-describedby={describedBy} invalid={invalid} placeholder="00000000-0000-0000-0000-000000000000" {...register("actorId")} />
          )}
        </Field>

        <Field
          label="Institution ID"
          required
          helper="Scopes which corpus your questions search."
          error={errors.institutionId?.message}
        >
          {({ id, describedBy, invalid }) => (
            <Input id={id} aria-describedby={describedBy} invalid={invalid} placeholder="00000000-0000-0000-0000-000000000000" {...register("institutionId")} />
          )}
        </Field>

        <Button type="submit" loading={isSubmitting}>
          Continue
        </Button>
      </form>
    </main>
  );
}
