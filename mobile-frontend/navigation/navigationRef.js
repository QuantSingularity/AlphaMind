import { createNavigationContainerRef } from "@react-navigation/native";

// Lets code outside a screen (the auth redirect in App.js) drive navigation.
export const navigationRef = createNavigationContainerRef();

export default navigationRef;
