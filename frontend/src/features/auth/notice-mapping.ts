import type { TranslationDictionary } from '@/lib/i18n/it';
import type { AuthProvider } from './schemas';

export type AuthNoticeVariant = 'error' | 'warn' | 'success';

export interface AuthNoticeData {
  variant: AuthNoticeVariant;
  title: string;
  description: string;
  actionLabel?: string;
}

export interface MapAuthErrorOptions {
  context?: 'login' | 'signup' | 'verify';
  provider?: AuthProvider;
}

export function createPasswordResetSuccessNotice(t: TranslationDictionary): AuthNoticeData {
  return {
    variant: 'success',
    title: t.auth.notices.passwordResetSuccessTitle,
    description: t.auth.notices.passwordResetSuccessDesc,
  };
}

/**
 * Client-only banner triggered after the 10-minute timer on the verify screen.
 * Never created from a server error response.
 */
export function createCodeExpiredNotice(t: TranslationDictionary): AuthNoticeData {
  return {
    variant: 'error',
    title: t.auth.notices.codeExpiredTitle,
    description: t.auth.notices.codeExpiredDesc,
    actionLabel: t.auth.verify.sendNewCodeAction,
  };
}

/**
 * Maps contract error codes to safe, pre-approved banners from auth-messages.png.
 * Unknown codes (and any server `code_expired` claim) fall back to a generic message
 * so raw server text is never shown.
 */
export function mapAuthErrorToNotice(
  code: string,
  t: TranslationDictionary,
  options: MapAuthErrorOptions = {},
): AuthNoticeData {
  const n = t.auth.notices;

  switch (code) {
    case 'invalid_credentials':
      return {
        variant: 'error',
        title: n.invalidCredentialsTitle,
        description: n.invalidCredentialsDesc,
      };
    case 'email_taken':
      return {
        variant: 'error',
        title: n.emailTakenTitle,
        description: n.emailTakenDesc,
      };
    case 'too_many_wrong_codes':
      return {
        variant: 'error',
        title: n.tooManyWrongCodesTitle,
        description: n.tooManyWrongCodesDesc,
      };
    case 'too_many_attempts':
      if (options.context === 'verify') {
        return {
          variant: 'error',
          title: n.tooManyWrongCodesTitle,
          description: n.tooManyWrongCodesDesc,
        };
      }
      return {
        variant: 'warn',
        title: n.tooManyAttemptsTitle,
        description: n.tooManyAttemptsDesc,
      };
    case 'email_not_verified':
      return {
        variant: 'warn',
        title: n.emailNotVerifiedTitle,
        description: n.emailNotVerifiedDesc,
        actionLabel: n.enterCodeAction,
      };
    case 'oauth_email_unverified': {
      const title =
        options.provider === 'google'
          ? n.oauthEmailUnverifiedGoogleTitle
          : options.provider === 'github'
            ? n.oauthEmailUnverifiedGithubTitle
            : n.oauthEmailUnverifiedGenericTitle;
      return {
        variant: 'error',
        title,
        description: n.oauthEmailUnverifiedDesc,
      };
    }
    case 'oauth_failed':
    case 'oauth_state_invalid': {
      const title =
        options.provider === 'google'
          ? n.oauthFailedGoogleTitle
          : options.provider === 'github'
            ? n.oauthFailedGithubTitle
            : n.oauthFailedGenericTitle;
      return {
        variant: 'error',
        title,
        description: n.oauthFailedDesc,
      };
    }
    case 'pending_approval':
      return {
        variant: 'warn',
        title: n.pendingApprovalTitle,
        description: n.pendingApprovalDesc,
      };
    case 'signup_closed':
      return {
        variant: 'error',
        title: n.signupClosedTitle,
        description: n.signupClosedDesc,
      };
    case 'mail_unavailable':
      return {
        variant: 'error',
        title: n.mailUnavailableTitle,
        description: n.mailUnavailableDesc,
      };
    case 'csrf_invalid':
    case 'invalid_csrf_payload':
      return {
        variant: 'error',
        title: n.csrfInvalidTitle,
        description: n.csrfInvalidDesc,
      };
    case 'invalid_code':
      return {
        variant: 'error',
        title: n.invalidCodeTitle,
        description: n.invalidCodeDesc,
      };
    default:
      return {
        variant: 'error',
        title: n.unknownTitle,
        description: n.unknownDesc,
      };
  }
}
