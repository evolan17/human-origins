import { Slot } from "@radix-ui/react-slot";
import { cva, type VariantProps } from "class-variance-authority";
import { ComponentProps } from "react";
import { twMerge } from "tailwind-merge";
import { clsx } from "clsx";
const buttonVariants = cva(
  "btn inline-flex items-center justify-center gap-2 disabled:opacity-50",
  {
    variants: {
      variant: { default: "solid", outline: "outlineBtn", ghost: "ghostBtn" },
    },
    defaultVariants: { variant: "default" },
  },
);
export function Button({
  className,
  variant,
  asChild = false,
  ...props
}: ComponentProps<"button"> &
  VariantProps<typeof buttonVariants> & { asChild?: boolean }) {
  const Comp = asChild ? Slot : "button";
  return (
    <Comp
      className={twMerge(clsx(buttonVariants({ variant }), className))}
      {...props}
    />
  );
}
