# Frontend - Captive Portal

This directory contains the frontend files for the captive portal that customers will use to access the WiFi service.

## Files

- `index.html` - Main landing page
- `login.html` - User login page
- `register.html` - New user registration page
- `packages.html` - Package selection page
- `payment.html` - Payment processing page
- `success.html` - Payment success confirmation page
- `styles.css` - Shared CSS styles

## How It Works

1. Users connect to the WiFi network and are redirected to the captive portal
2. They can either log in with existing credentials or register for a new account
3. After authentication, users select an internet package
4. Users complete payment via M-Pesa STK Push
5. Upon successful payment, users are granted internet access

## Integration with Backend

The frontend communicates with the backend API for:
- User authentication and registration
- Package information retrieval
- Payment processing via M-Pesa
- MikroTik user provisioning

## Development

To serve the frontend files locally for development:

```bash
# Using Python 3
python -m http.server 8080

# Or using Node.js (if http-server is installed)
npx http-server -p 8080
```

Then visit http://localhost:8080 in your browser.

## Customization

To customize the captive portal for your brand:
1. Modify the HTML files to change content and structure
2. Update `styles.css` to change colors, fonts, and layout
3. Replace any placeholder text with your actual service information