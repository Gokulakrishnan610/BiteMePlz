import React, { createContext, useContext, useState, useEffect, useRef } from 'react';
import { useToast } from '../components/ToastContainer';
import { useAuth } from './AuthContext';

export interface CartItem {
  id: string;
  product_id: string | { id: string };
  name: string;
  image: string;
  price: number;
  quantity: number;
  stock: number;
  stock_mode: 'stock' | 'live_stock';
  shop_id: string | { id: string };
  shop_name: string;
}

interface CartContextType {
  cartItems: CartItem[];
  addToCart: (item: CartItem) => void;
  removeFromCart: (productId: string, shop_id: string) => void;
  updateQuantity: (productId: string, shop_id: string, quantity: number) => void;
  clearCart: () => void;
  getTotalPrice: () => number;
  getTotalItems: () => number;
  getItemsByShop: () => { [shop_id: string]: { items: CartItem[], shop_name: string } };
  getShopIds: () => string[];
}

const CartContext = createContext<CartContextType | undefined>(undefined);

export const useCart = () => {
  const context = useContext(CartContext);
  if (!context) {
    throw new Error('useCart must be used within a CartProvider');
  }
  return context;
};

export const CartProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { showSuccess } = useToast();
  const { setCartResetCallback, user } = useAuth();
  const [cartItems, setCartItems] = useState<CartItem[]>([]);

  // Get user-specific cart key
  const getCartKey = () => {
    return user ? `cartItems_${user._id}` : 'cartItems_guest';
  };

  // Initialize cart from localStorage
  useEffect(() => {
    const cartKey = getCartKey();
    const storedCart = localStorage.getItem(cartKey);
    
    if (storedCart) {
      try {
        setCartItems(JSON.parse(storedCart));
      } catch (error) {
        // Clear corrupted data
        localStorage.removeItem(cartKey);
        setCartItems([]);
      }
    } else {
      setCartItems([]);
    }
  }, [user?._id]); // Re-run when user changes

  // Save to localStorage only after the student changes the cart. (Saving on every render
  // used to overwrite the saved cart with an empty list while the page was still loading,
  // so a refresh emptied the cart.)
  const dirty = useRef(false);
  useEffect(() => {
    if (!dirty.current) return;
    dirty.current = false;
    localStorage.setItem(getCartKey(), JSON.stringify(cartItems));
  }, [cartItems, user?._id]);

  // Clear cart when user changes to ensure fresh start
  useEffect(() => {
    if (user?._id) {
      // Clear any old cart data from previous users
      const oldCartKeys = Object.keys(localStorage).filter(key => 
        key.startsWith('cartItems_') && !key.includes(user._id)
      );
      oldCartKeys.forEach(key => localStorage.removeItem(key));
    }
  }, [user?._id]);

  const addToCart = (item: CartItem) => {
    // Check if item already exists in cart (same product from same shop)
    const existingItem = cartItems.find(i => 
      i.product_id === item.product_id && i.shop_id === item.shop_id
    );
    
    if (existingItem) {
      // Update quantity if it exists
      dirty.current = true;
    setCartItems(
        cartItems.map(i =>
          i.product_id === item.product_id && i.shop_id === item.shop_id
            ? { ...i, quantity: item.stock_mode === 'live_stock' ? i.quantity + item.quantity : Math.min(i.quantity + item.quantity, i.stock) }
            : i
        )
      );
      // Removed cart update popup per UX request
    } else {
      // Add new item
      dirty.current = true;
    setCartItems([...cartItems, item]);
      // Removed add-to-cart popup per UX request
    }
  };

  const removeFromCart = (productId: string, shop_id: string) => {
    dirty.current = true;
    setCartItems(cartItems.filter(item => 
      !(item.product_id === productId && item.shop_id === shop_id)
    ));
  };

  const updateQuantity = (productId: string, shop_id: string, quantity: number) => {
    dirty.current = true;
    setCartItems(
      cartItems.map(item =>
        item.product_id === productId && item.shop_id === shop_id
          ? { ...item, quantity: item.stock_mode === 'live_stock' ? quantity : Math.min(quantity, item.stock) }
          : item
      )
    );
  };

  const clearCart = () => {
    dirty.current = true;
    setCartItems([]);
    const cartKey = getCartKey();
    localStorage.removeItem(cartKey);
  };

  // Register the clearCart function with AuthContext
  useEffect(() => {
    setCartResetCallback(() => clearCart);
  }, [setCartResetCallback]);

  const getTotalPrice = () => {
    return cartItems.reduce((total, item) => total + (item.price * item.quantity), 0);
  };

  const getTotalItems = () => {
    return cartItems.reduce((total, item) => total + item.quantity, 0);
  };

  const getItemsByShop = () => {
    const itemsByShop: { [shop_id: string]: { items: CartItem[], shop_name: string } } = {};
    
    cartItems.forEach(item => {
      const shopId = typeof item.shop_id === 'object' ? item.shop_id.id : item.shop_id;
      if (!itemsByShop[shopId]) {
        itemsByShop[shopId] = { items: [], shop_name: item.shop_name };
      }
      itemsByShop[shopId].items.push(item);
    });
    
    return itemsByShop;
  };

  const getShopIds = () => {
    return [...new Set(cartItems.map(item => typeof item.shop_id === 'object' ? item.shop_id.id : item.shop_id))];
  };

  return (
    <CartContext.Provider value={{
      cartItems,
      addToCart,
      removeFromCart,
      updateQuantity,
      clearCart,
      getTotalPrice,
      getTotalItems,
      getItemsByShop,
      getShopIds
    }}>
      {children}
    </CartContext.Provider>
  );
};